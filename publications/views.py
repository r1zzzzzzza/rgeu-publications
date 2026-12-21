from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Q
from django.db import transaction
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils import timezone
from django.views.decorators.cache import never_cache
from .models import Publication, Profile, Branch, Faculty, Department, News, Feedback, ChatMessage
from .forms import SignupForm, PublicationForm, FeedbackForm, ChatForm, ResendForm
User=get_user_model()

def public_qs():
    return Publication.objects.filter(status=Publication.Status.PUBLISHED).select_related('author','author__profile','department__faculty').prefetch_related('other_departments__faculty','contributors__user','contributors__department__faculty')

def visible_publication(request,pk):
    qs=Publication.objects.select_related('author','author__profile','department__faculty').prefetch_related('other_departments__faculty','contributors__user','contributors__department__faculty')
    if not request.user.is_staff:
        q=Q(status=Publication.Status.PUBLISHED)
        if request.user.is_authenticated: q |= Q(author=request.user)
        qs=qs.filter(q)
    return get_object_or_404(qs,pk=pk)

def home(request):
    qs=public_qs()
    return render(request,'home.html',{'latest':qs[:3],'total':qs.count(),'teachers':Profile.objects.filter(is_teacher=True).filter(Q(user__publications__status='published') | Q(credited_works__status='published')).distinct().count(),'departments_count':Department.objects.count(),'news':News.objects.filter(published=True)[:2]})

def catalog(request):
    qs=public_qs()
    q=request.GET.get('q','').strip()[:250]
    department=request.GET.get('department',''); kind=request.GET.get('kind',''); year=request.GET.get('year','')
    branch = request.GET.get('branch', '')
    faculty = request.GET.get('faculty', '')
    departments = Department.objects.all()
    if branch:
        departments = departments.filter(faculty__branch=branch)
    if faculty.isascii() and faculty.isdigit() and len(faculty)<10:
        departments = departments.filter(faculty_id=faculty)
    if department.isascii() and department.isdigit() and len(department)<10:
        departments = departments.filter(pk=department)
    if branch or faculty or department:
        matches = Q(department__in=departments) | Q(other_departments__in=departments)
        if branch and not (faculty or department):
            matches |= Q(contributors__department=None, contributors__standalone_branch=branch)
        qs = qs.filter(matches).distinct()
    for field, choices in [('vak', Publication.Vak), ('rinc', Publication.Rinc)]:
        value = request.GET.get(field)
        if value in choices.values or value == 'unknown':
            qs = qs.filter(kind='article', **{field: '' if value == 'unknown' else value})
    if kind in Publication.Kind.values: qs=qs.filter(kind=kind)
    if year.isascii() and year.isdigit() and len(year)==4: qs=qs.filter(year=int(year))
    if q:
        words=q.casefold().split()
        qs=[p for p in qs if all(w in ' '.join([p.title,p.author_name, *[c.full_name+' '+c.position for c in p.contributors.all()],p.coauthors,p.abstract,p.journal,p.department.name if p.department else "",str(p.department.faculty.get_branch_display())+' '+p.department.faculty.name if p.department else "", *[d.faculty.get_branch_display()+' '+str(d.faculty)+' '+d.name for d in p.other_departments.all()]]).casefold() for w in words)]
    years=public_qs().order_by('-year').values_list('year',flat=True).distinct()
    params=request.GET.copy(); params.pop('page',None)
    return render(request,'catalog.html',{'page_obj':Paginator(qs,8).get_page(request.GET.get('page')),'q':q,'branches':Branch.choices, 'selected_branch':branch, 'faculties':Faculty.objects.all(), 'selected_faculty':faculty,
        'vak_options':Publication.Vak.choices,'rinc_options':Publication.Rinc.choices,
        'selected_department':department,'selected_kind':kind,'selected_year':year,'departments':Department.objects.all(),'kinds':Publication.Kind.choices,'years':years,'querystring':params.urlencode()})

def author_rows(work):
    people = list(work.contributors.all())
    matches = {}
    for person in people:
        user = person.user
        short = f'{user.last_name} {user.first_name[:1]}.{person.patronymic[:1]}.'
        for key in (short, person.full_name):
            matches[key] = person if key not in matches else None

    rows = []
    seen = set()
    if work.byline:
        names = ' '.join(work.byline.split()).removesuffix(' и др.').split(', ')
    else:
        rows.append((work.author_name, work.department, ''))
        names = [work.coauthors] if work.coauthors else []

    for name in names:
        person = matches.get(name)
        if person:
            rows.append((person.full_name, person.department, person.position))
            seen.add(person.pk)
        else:
            rows.append((name, None, ''))
    for person in people:
        if person.pk not in seen:
            rows.append((person.full_name, person.department, person.position))

    # Older articles store a single coauthor and their department separately.
    if not work.byline and not people and work.coauthors and not any(
        mark in work.coauthors for mark in ',;\n'
    ):
        departments = list(work.other_departments.all())
        if len(departments) == 1:
            rows[-1] = (work.coauthors, departments[0], '')
    return rows


def detail(request, pk):
    work = visible_publication(request, pk)
    return render(request, 'detail.html', {
        'publication': work,
        'authors': author_rows(work),
        'more_authors': work.byline.rstrip().endswith(' и др.'),
    })

def download(request,pk):
    p=visible_publication(request,pk)
    if not p.file: raise Http404('Файл не найден.')
    try: handle=p.file.open('rb')
    except (FileNotFoundError,OSError): raise Http404('Файл не найден.')
    return FileResponse(handle,as_attachment=True,filename=f'publication-{p.pk}{Path(p.file.name).suffix}',content_type='application/octet-stream')

def send_activation(request,user):
    uid=urlsafe_base64_encode(force_bytes(user.pk)); token=default_token_generator.make_token(user)
    link=request.build_absolute_uri(reverse('activate',args=[uid,token]))
    send_mail('Подтверждение регистрации — РГЭУ (РИНХ)',f'Для подтверждения электронной почты перейдите по ссылке:\n{link}',settings.DEFAULT_FROM_EMAIL,[user.email])

def signup(request):
    if request.user.is_authenticated: return redirect('dashboard')
    form=SignupForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        user=form.save()
        try: send_activation(request,user)
        except Exception:
            messages.warning(request,'Учётная запись создана, но письмо не отправилось. Попробуйте отправить его повторно.')
        return redirect('activation_sent')
    return render(request,'signup.html',{'form':form})

def activation_sent(request): return render(request,'activation_sent.html')

def activate(request,uidb64,token):
    try: user=User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (User.DoesNotExist,ValueError,TypeError,OverflowError,UnicodeDecodeError): user=None
    if user and not user.is_active and default_token_generator.check_token(user,token):
        with transaction.atomic():
            profile=Profile.objects.filter(user=user,email_verified=False).first()
            if profile:
                profile.email_verified=True; profile.save(update_fields=['email_verified'])
                user.is_active=True; user.save(update_fields=['is_active'])
                messages.success(request,'Почта подтверждена. Теперь вы можете войти.'); return redirect('login')
    return render(request,'activation_invalid.html',status=400)

def resend(request):
    form=ResendForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        user=User.objects.filter(email__iexact=form.cleaned_data['email'],is_active=False,profile__email_verified=False).first()
        if user:
            try: send_activation(request,user)
            except Exception: messages.warning(request,'Не удалось отправить письмо. Проверьте настройки SMTP.')
        return redirect('activation_sent')
    return render(request,'generic_form.html',{'form':form,'title':'Повторная отправка письма','button':'Отправить'})

@login_required
def dashboard(request):
    return render(request,'dashboard.html',{'profile':getattr(request.user,'profile',None),'publications':Publication.objects.filter(author=request.user).select_related('department')})

def teacher_profile(request):
    p=getattr(request.user,'profile',None)
    if not p: messages.warning(request,'Для добавления публикаций необходим профиль преподавателя.'); return None
    return p

@login_required
def publication_create(request):
    profile=teacher_profile(request)
    if not profile or not profile.department_id: return redirect('dashboard')
    form=PublicationForm(request.POST or None,request.FILES or None,instance=Publication(author=request.user, department=profile.department))
    if request.method=='POST' and form.is_valid():
        p=form.save(commit=False); p.author=request.user; p.department=profile.department; p.save()
        messages.success(request,'Публикация отправлена на проверку.'); return redirect('dashboard')
    return render(request,'publication_form.html',{'form':form,'title':'Добавление публикации','button':'Сохранить','profile':profile})

@login_required
def publication_edit(request,pk):
    p=get_object_or_404(Publication,pk=pk,author=request.user)
    form=PublicationForm(request.POST or None,request.FILES or None,instance=p)
    if request.method=='POST' and form.is_valid():
        p=form.save(commit=False); p.status=Publication.Status.PENDING; p.save(); messages.success(request,'Изменения сохранены. Публикация снова на проверке.'); return redirect('dashboard')
    return render(request,'publication_form.html',{'form':form,'title':'Редактирование публикации','button':'Сохранить','profile':getattr(request.user,'profile',None),'publication':p})

@login_required
def publication_delete(request,pk):
    p=get_object_or_404(Publication,pk=pk,author=request.user)
    if request.method=='POST':
        p.delete(); messages.success(request,'Публикация удалена.'); return redirect('dashboard')
    return render(request,'delete.html',{'publication':p})

def news(request): return render(request,'news.html',{'items':News.objects.filter(published=True)})
def news_detail(request,pk): return render(request,'news_detail.html',{'item':get_object_or_404(News,pk=pk,published=True)})

def feedback(request):
    initial={'name':request.user.get_full_name(),'email':request.user.email} if request.user.is_authenticated else {}
    form=FeedbackForm(request.POST or None,initial=initial)
    if request.method=='POST' and form.is_valid():
        item=form.save()
        try: send_mail('Обращение: '+item.subject,f'{item.name} ({item.email})\n\n{item.body}',settings.DEFAULT_FROM_EMAIL,[settings.CONTACT_EMAIL])
        except Exception: messages.warning(request,'Обращение сохранено в системе, но уведомление по почте не отправлено.')
        messages.success(request,'Спасибо! Ваше обращение принято.'); return redirect('feedback')
    return render(request,'feedback.html',{'form':form})

@login_required
def chat(request,pk=None):
    if request.user.is_staff and pk is None:
        users=User.objects.filter(support_thread__isnull=False).distinct().order_by('last_name','first_name')
        return render(request,'threads.html',{'users':users})
    if pk is not None and not request.user.is_staff: raise Http404()
    owner=get_object_or_404(User,pk=pk,is_staff=False) if pk is not None else request.user
    form=ChatForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        msg=form.save(commit=False); msg.owner=owner; msg.sender=request.user; msg.save()
        return redirect('chat_thread',pk=owner.pk) if pk is not None else redirect('chat')
    return render(request,'chat.html',{'form':form,'owner':owner,'chat_messages':owner.support_thread.select_related('sender'),'feed_url':reverse('chat_feed_thread',args=[owner.pk]) if pk is not None else reverse('chat_feed')})

@never_cache
@login_required
def chat_feed(request,pk=None):
    if pk is not None and not request.user.is_staff: raise Http404()
    if request.user.is_staff and pk is None: raise Http404()
    owner=get_object_or_404(User,pk=pk,is_staff=False) if pk is not None else request.user
    return JsonResponse({'messages':[{'body':m.body,'own':m.sender_id==request.user.pk,'sender':'Вы' if m.sender_id==request.user.pk else ('Администратор' if m.sender.is_staff else m.sender.get_full_name() or m.sender.username),'date':timezone.localtime(m.created_at).strftime('%d.%m.%Y %H:%M')} for m in owner.support_thread.select_related('sender')]})
