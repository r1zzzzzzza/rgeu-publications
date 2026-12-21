from secrets import token_urlsafe
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.conf import settings
from publications.models import Department, Profile, Publication, News, ChatMessage, current_year

def sample_pdf():
    # Minimal valid PDF with a clearly labelled, fictional demonstration document.
    content=b'BT /F1 20 Tf 55 740 Td (DEMO PUBLICATION - educational sample) Tj ET'
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',b'<< /Length '+str(len(content)).encode()+b' >>\nstream\n'+content+b'\nendstream']
    out=b'%PDF-1.4\n'; offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(out)); out+=f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n'
    xref=len(out); out+=f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode()+b''.join(f'{off:010d} 00000 n \n'.encode() for off in offsets[1:]); out+=f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode(); return out

class Command(BaseCommand):
    help='Заполняет локальную базу вымышленными демонстрационными данными.'
    def handle(self,*args,**kwargs):
        if not settings.DEBUG: raise CommandError('Демонстрационные учётные записи разрешены только при DJANGO_DEBUG=1.')
        d=Department.objects.get(name='Информационных систем и прикладной информатики')
        teacher,created=User.objects.get_or_create(username='teacher_demo',defaults={'first_name':'Иван','last_name':'Иванов','email':'teacher@example.test','is_active':True})
        if created:
            password = token_urlsafe(18)
            teacher.set_password(password)
            teacher.save()
            self.stdout.write(f'{teacher.username} — пароль для локального входа: {password}')
        Profile.objects.get_or_create(user=teacher,defaults={'patronymic':'Иванович','department':d,'email_verified':True})
        admin,created=User.objects.get_or_create(username='admin_demo',defaults={'email':'admin@example.test','is_staff':True,'is_superuser':True,'is_active':True})
        if created:
            password = token_urlsafe(18)
            admin.set_password(password)
            admin.save()
            self.stdout.write(f'{admin.username} — пароль для локального входа: {password}')
        records=[('Современные веб-технологии в образовании','article',current_year(),'Демонстрационная аннотация: обзор принципов разработки веб-приложений и образовательных платформ.','published'),('Методы проектирования информационных систем','book',current_year()-1,'Демонстрационная аннотация: проектирование информационных моделей и баз данных.','published'),('Применение машинного обучения в анализе данных','report',current_year(),'Демонстрационная аннотация: использование моделей для исследования данных.','published'),('Разработка информационной системы учёта публикаций','article',current_year(),'Пример новой публикации, ожидающей проверки администратором.','pending')]
        for title,kind,year,abstract,status in records:
            if not Publication.objects.filter(title=title,author=teacher).exists():
                p=Publication(title=title,kind=kind,year=year,abstract=abstract,status=status,author=teacher,department=d)
                p.file.save('demo.pdf',ContentFile(sample_pdf()),save=False); p.save()
        for title,body in [('Открыт каталог научных публикаций','Демонстрационная новость о запуске учебного проекта. Преподаватели могут добавлять работы через личный кабинет.'),('Научная деятельность университета','Демонстрационная запись для проверки работы блога и новостной ленты.')]: News.objects.get_or_create(title=title,defaults={'body':body})
        if not teacher.support_thread.exists():
            ChatMessage.objects.create(owner=teacher,sender=teacher,body='Здравствуйте! Как опубликовать новую статью?')
            ChatMessage.objects.create(owner=teacher,sender=admin,body='Здравствуйте! Добавьте файл и аннотацию в личном кабинете. Мы проверим публикацию.')
