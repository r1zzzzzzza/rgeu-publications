import re, tempfile
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from .models import Department, Profile, Publication, Feedback, ChatMessage, current_year
from .management.commands.seed_demo import sample_pdf

@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class ServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.dep=Department.objects.first()
        cls.teacher=User.objects.create_user(username='teacher',password='Test-password-42!',email='teacher@example.test',first_name='Иван',last_name='Иванов')
        Profile.objects.create(user=cls.teacher,department=cls.dep,email_verified=True)
        cls.other=User.objects.create_user(username='other',password='Test-password-42!',email='other@example.test')
        Profile.objects.create(user=cls.other,department=cls.dep,email_verified=True)
        cls.admin=User.objects.create_superuser(username='moderator',password='Test-password-42!',email='moderator@example.test')
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.settings_context=override_settings(MEDIA_ROOT=self.temp.name);self.settings_context.enable();self.addCleanup(self.settings_context.disable)
    def new_file(self): return SimpleUploadedFile('sample.pdf',sample_pdf(),content_type='application/pdf')
    def add_publication(self,status='pending'):
        return Publication.objects.create(author=self.teacher,department=self.dep,title='Современные веб-технологии',kind='article',year=current_year(),abstract='Тестовая аннотация',file=self.new_file(),status=status)
    def test_public_pages_and_departments(self):
        self.assertEqual(Department.objects.count(),39)
        for name in ['home','catalog','news','feedback','login','signup','password_reset']:
            self.assertEqual(self.client.get(reverse(name)).status_code,200,name)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code,302)
    def test_registration_activation(self):
        response=self.client.post(reverse('signup'),{'last_name':'Петров','first_name':'Пётр','patronymic':'Петрович','branch':self.dep.faculty.branch,'faculty':self.dep.faculty_id,'department':self.dep.pk,'username':'petrov','email':'petrov@example.test','password1':'Strong-Course-987!','password2':'Strong-Course-987!'})
        self.assertRedirects(response,reverse('activation_sent'));u=User.objects.get(username='petrov');self.assertFalse(u.is_active);self.assertEqual(len(mail.outbox),1)
        link=re.search(r'http://testserver(\S+)',mail.outbox[0].body).group(1)
        self.assertRedirects(self.client.get(link),reverse('login'));u.refresh_from_db();self.assertTrue(u.is_active);self.assertTrue(u.profile.email_verified)
        self.assertTrue(self.client.login(username='petrov',password='Strong-Course-987!'))
    def test_duplicate_email(self):
        response=self.client.post(reverse('signup'),{'last_name':'Петров','first_name':'Пётр','branch':self.dep.faculty.branch,'faculty':self.dep.faculty_id,'department':self.dep.pk,'username':'petrov','email':'TEACHER@example.test','password1':'Strong-Course-987!','password2':'Strong-Course-987!'})
        self.assertEqual(response.status_code,200);self.assertFalse(User.objects.filter(username='petrov').exists())
    def test_catalog_and_permissions(self):
        p=self.add_publication();self.assertEqual(self.client.get(reverse('detail',args=[p.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse('download',args=[p.pk])).status_code,404)
        self.client.force_login(self.other);self.assertEqual(self.client.get(reverse('publication_edit',args=[p.pk])).status_code,404)
        self.client.force_login(self.teacher);self.assertEqual(self.client.get(reverse('detail',args=[p.pk])).status_code,200)
        self.client.logout();p.status='published';p.save()
        r=self.client.get(reverse('catalog'),{'q':'современные','department':self.dep.pk,'kind':'article','year':current_year()});self.assertContains(r,p.title)
        r=self.client.get(reverse('download',args=[p.pk]));self.assertEqual(r.status_code,200);self.assertTrue(b''.join(r.streaming_content).startswith(b'%PDF'));r.close()
    def test_crud_moderation(self):
        self.client.force_login(self.teacher);r=self.client.post(reverse('publication_create'),{'title':'Новая работа','kind':'article','year':current_year(),'coauthors':'','abstract':'Текст','file':self.new_file()});self.assertRedirects(r,reverse('dashboard'))
        p=Publication.objects.get(title='Новая работа');self.assertEqual(p.status,'pending');self.assertEqual(p.author,self.teacher)
        self.client.force_login(self.admin);self.client.post(reverse('admin:publications_publication_changelist'),{'action':'approve','_selected_action':p.pk,'index':0});p.refresh_from_db();self.assertEqual(p.status,'published')
        self.client.force_login(self.teacher);r=self.client.post(reverse('publication_edit',args=[p.pk]),{'title':'Изменённая работа','kind':'article','year':current_year(),'coauthors':'','abstract':'Новый текст'});self.assertRedirects(r,reverse('dashboard'));p.refresh_from_db();self.assertEqual(p.status,'pending');self.assertTrue(p.file)
        self.client.post(reverse('publication_delete',args=[p.pk]));self.assertFalse(Publication.objects.filter(pk=p.pk).exists())
    def test_file_validation(self):
        self.client.force_login(self.teacher);r=self.client.post(reverse('publication_create'),{'title':'Недопустимый файл','kind':'article','year':current_year(),'abstract':'Текст','file':SimpleUploadedFile('bad.exe',b'bad')});self.assertEqual(r.status_code,200);self.assertFalse(Publication.objects.filter(title='Недопустимый файл').exists())
    def test_chat_and_feedback(self):
        self.client.force_login(self.teacher);self.client.post(reverse('chat'),{'body':'Здравствуйте'});self.assertEqual(ChatMessage.objects.filter(owner=self.teacher).count(),1)
        self.client.force_login(self.other);self.assertEqual(self.client.get(reverse('chat_thread',args=[self.teacher.pk])).status_code,404)
        self.client.force_login(self.admin);self.client.post(reverse('chat_thread',args=[self.teacher.pk]),{'body':'Ответ'});self.client.force_login(self.teacher);self.assertEqual(len(self.client.get(reverse('chat_feed')).json()['messages']),2)
        self.client.post(reverse('feedback'),{'name':'Иван','email':'teacher@example.test','subject':'Вопрос','body':'Помогите'});self.assertTrue(Feedback.objects.filter(subject='Вопрос').exists())

    def test_import_and_faculty_filters(self):
        from django.core.management import call_command
        from .models import Faculty
        self.assertEqual(Faculty.objects.count(), 7)
        for _ in range(2):
            call_command('import_articles')
        self.assertEqual(Publication.objects.filter(rinc='yes').count(), 3)
        for name, count in [('Маркетинга и рекламы', 2), ('Мировой экономики и международных отношений', 3)]:
            dep = Department.objects.get(name=name)
            response = self.client.get(reverse('catalog'), dict(faculty=dep.faculty_id, vak='k2', rinc='yes'))
            self.assertEqual(response.context['page_obj'].paginator.count, count)
        article = Publication.objects.first()
        self.assertContains(self.client.get(reverse('detail', args=[article.pk])), article.source)
        article.kind = 'book'
        article.full_clean()
        self.assertEqual((article.vak, article.rinc), ('', ''))

    def test_external_records(self):
        from django.core.management import call_command
        for _ in range(2):
            call_command('import_elibrary')
        works = Publication.objects.filter(year=2026, author=None)
        self.assertEqual(works.count(), 70)
        self.assertTrue(all(name.strip() for name in works.values_list('byline', flat=True)))
        self.assertEqual(self.client.get(reverse('home')).context['teachers'], 81)
        self.assertEqual(works.filter(contributors__user__last_name='Медведева').count(), 2)
        joint = works.get(source__endswith='93490257')
        self.assertFalse(joint.contributors.get(user__last_name='Асмус').is_teacher)
        self.assertEqual(joint.contributors.get(user__last_name='Мажара').department.name, 'Маркетинга и рекламы')
        self.assertEqual(joint.contributors.get(user__last_name='Коновалов').full_name, 'Коновалов Михаил Юрьевич')
        self.assertFalse(Profile.objects.filter(user__last_name='Бадмаева').exists())
        self.assertEqual(works.filter(contributors__user__last_name='Федоров').count(), 7)
        branch = Department.objects.get(name='Психологии').faculty
        self.assertEqual(branch.branch, 'taganrog')
        self.assertNotIn('Чехова', branch.name)
        for key, expected in [('taganrog', True), ('rostov', False), ('yeisk', False)]:
            response = self.client.get(reverse('catalog'), {'branch': key, 'faculty': branch.pk})
            self.assertEqual(bool(response.context['page_obj'].paginator.count), expected)
        yeisk = self.client.get(reverse('catalog'), {'branch': 'yeisk'})
        self.assertEqual(yeisk.context['page_obj'].paginator.count, 1)
        self.assertContains(yeisk, 'data-branch="taganrog"')
        signup = self.client.post(reverse('signup'), {'branch':'rostov','faculty':branch.pk})
        self.assertIn('faculty', signup.context['form'].errors)
        page = self.client.get(reverse('catalog'), {'faculty': branch.pk, 'q': 'Макарова Елена'})
        self.assertGreater(page.context['page_obj'].paginator.count, 0)
        call_command('import_articles')
        self.assertEqual(self.client.get(reverse('home')).context['teachers'], 82)
        self.assertEqual(works.filter(contributors__user__last_name='Хахонова').count(), 2)
        self.assertEqual(works.order_by().values('source').distinct().count(), 70)
        work = works.get(title='¡HOLA, ESPAÑOL!')
        self.assertContains(self.client.get(reverse('catalog'), {'q': work.title}), work.title)
        response = self.client.get(reverse('detail', args=[work.pk]))
        self.assertContains(response, work.source)
        self.assertNotContains(response, 'ВАК')
        self.assertNotContains(response, 'Скачать файл')

    def test_author_affiliations(self):
        from django.core.management import call_command
        call_command('import_elibrary')
        work = Publication.objects.get(source__endswith='91296273')
        response = self.client.get(reverse('detail', args=[work.pk]))
        rows = response.context['authors']
        self.assertEqual(len(rows), 20)
        self.assertEqual(rows[0][0], 'Родионова Наталья Дмитриевна')
        self.assertIn('Экономической теории', rows[0][1].name)
        self.assertIn(('Семенюта Ольга Гетовна', Department.objects.get(name='Банковского дела'), ''), rows)
        self.assertIn(('Бадмаева А.М.', None, ''), rows)
        self.assertContains(response, 'И другие авторы')
        self.assertNotContains(response, 'Филиал соавтора')
