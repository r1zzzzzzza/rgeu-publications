from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from pathlib import Path
import uuid

def current_year():
    return timezone.localdate().year

def validate_size(file):
    if file.size > 20*1024*1024:
        raise ValidationError('Размер файла не должен превышать 20 МБ.')

def publication_path(instance, filename):
    return f'publications/{uuid.uuid4().hex}{Path(filename).suffix.lower()}'

class Branch(models.TextChoices):
    ROSTOV = 'rostov', 'Головной вуз (Ростов-на-Дону)'
    TAGANROG = 'taganrog', 'Таганрог — ТИ имени А. П. Чехова'
    YEISK = 'yeisk', 'Ейск'


class Faculty(models.Model):
    branch = models.CharField('Филиал', max_length=20, choices=Branch.choices, default=Branch.ROSTOV)
    name = models.CharField('Название факультета', max_length=250, unique=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Факультет'
        verbose_name_plural = 'Факультеты'

    def __str__(self):
        return self.name


class Department(models.Model):
    faculty = models.ForeignKey(Faculty, on_delete=models.PROTECT, verbose_name='Факультет')
    name = models.CharField('Название кафедры', max_length=250, unique=True)
    class Meta:
        ordering = ['name']
        verbose_name = 'Кафедра'
        verbose_name_plural = 'Кафедры'
    def __str__(self): return self.name

class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile', verbose_name='Пользователь')
    patronymic = models.CharField('Отчество',max_length=100,blank=True)
    email_verified = models.BooleanField('Почта подтверждена',default=False)
    department = models.ForeignKey(Department,on_delete=models.PROTECT,verbose_name='Кафедра', null=True, blank=True)
    standalone_branch = models.CharField('Филиал без кафедры', max_length=20, choices=Branch.choices, blank=True)
    position = models.CharField('Должность', max_length=150, blank=True)
    is_teacher = models.BooleanField('Преподаватель', default=True)

    def clean(self):
        super().clean()
        if not self.department_id and not self.position:
            raise ValidationError('Укажите кафедру или должность сотрудника.')

    @property
    def full_name(self): return ' '.join(filter(None,[self.user.last_name,self.user.first_name,self.patronymic])) or self.user.username
    def __str__(self): return self.full_name

class Publication(models.Model):
    class Kind(models.TextChoices):
        ARTICLE='article','Научная статья'
        MONOGRAPH='monograph','Монография'
        BOOK='book','Учебное пособие'
        REPORT='report','Доклад / тезисы'
        THESIS='thesis','Диссертация'
        TEXTBOOK='textbook','Учебник'
        COLLECTION='collection','Сборник'
        CERTIFICATE='certificate','Свидетельство о регистрации'
        OTHER='other','Другое'
    class Status(models.TextChoices):
        PENDING='pending','На проверке'
        PUBLISHED='published','Опубликовано'
        REJECTED='rejected','Отклонено'
    contributors = models.ManyToManyField(Profile, blank=True, related_name='credited_works', verbose_name='Преподаватели РГЭУ среди авторов')
    byline = models.TextField('Авторы по данным источника', blank=True)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.CASCADE,related_name='publications',verbose_name='Автор')
    department=models.ForeignKey(Department,null=True,blank=True,on_delete=models.PROTECT,verbose_name='Кафедра')
    class Vak(models.TextChoices):
        K1 = 'k1', 'К1'
        K2 = 'k2', 'К2'
        K3 = 'k3', 'К3'
        NO = 'no', 'Вне перечня'

    class Rinc(models.TextChoices):
        YES = 'yes', 'Входит'
        NO = 'no', 'Не входит'

    vak = models.CharField('Категория журнала ВАК', choices=Vak.choices, max_length=2, blank=True)
    rinc = models.CharField('Индексация статьи в РИНЦ', choices=Rinc.choices, max_length=3, blank=True)
    source = models.URLField('Ссылка на публикацию', blank=True)
    journal = models.CharField('Издание', max_length=250, blank=True)
    other_departments = models.ManyToManyField(Department, blank=True, related_name='joint_works', verbose_name='Кафедры соавторов')

    def clean(self):
        super().clean()
        if self.kind != self.Kind.ARTICLE:
            self.vak = self.rinc = ''
        if not self.source and not (self.author_id and self.department_id):
            raise ValidationError('Для работы без внешнего источника заполните автора и кафедру.')
        if not self.file and not self.source:
            raise ValidationError('Прикрепите файл или укажите ссылку на публикацию.')

    title=models.CharField('Название публикации',max_length=250)
    kind=models.CharField('Тип публикации',max_length=20,choices=Kind.choices)
    year=models.PositiveSmallIntegerField('Год издания',default=current_year,validators=[MinValueValidator(1900),MaxValueValidator(2100)])
    coauthors=models.CharField('Соавторы',max_length=250,blank=True)
    abstract=models.TextField('Аннотация',blank=True,max_length=5000)
    file=models.FileField('Файл',blank=True,upload_to=publication_path,validators=[FileExtensionValidator(['pdf','doc','docx','xls','xlsx','odt']),validate_size])
    status=models.CharField('Статус',max_length=12,choices=Status.choices,default=Status.PENDING)
    created_at=models.DateTimeField('Добавлено',auto_now_add=True)
    updated_at=models.DateTimeField('Обновлено',auto_now=True)
    class Meta:
        ordering=['-created_at']
        constraints = [models.CheckConstraint(
            condition=models.Q(kind='article') | models.Q(vak='', rinc=''),
            name='indices_only_for_articles',
        )]
        verbose_name='Публикация'
        verbose_name_plural='Публикации'
    @property
    def author_name(self):
        if self.byline or not self.author_id:
            return self.byline or 'Авторы не указаны'
        p=getattr(self.author,'profile',None)
        return p.full_name if p else self.author.get_full_name() or self.author.username
    def __str__(self): return self.title

class News(models.Model):
    title=models.CharField('Заголовок',max_length=200)
    body=models.TextField('Текст')
    published=models.BooleanField('Опубликовано',default=True)
    created_at=models.DateTimeField('Дата',auto_now_add=True)
    class Meta:
        ordering=['-created_at']
        verbose_name='Новость'
        verbose_name_plural='Новости'
    def __str__(self): return self.title

class Feedback(models.Model):
    name=models.CharField('Имя',max_length=150)
    email=models.EmailField('Электронная почта')
    subject=models.CharField('Тема',max_length=200)
    body=models.TextField('Сообщение',max_length=3000)
    created_at=models.DateTimeField('Дата',auto_now_add=True)
    handled=models.BooleanField('Обработано',default=False)
    class Meta:
        ordering=['-created_at']
        verbose_name='Обращение'
        verbose_name_plural='Обращения'
    def __str__(self): return self.subject

class ChatMessage(models.Model):
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='support_thread',verbose_name='Преподаватель')
    sender=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='sent_messages',verbose_name='Отправитель')
    body=models.TextField('Сообщение',max_length=2000)
    created_at=models.DateTimeField('Дата',auto_now_add=True)
    class Meta:
        ordering=['created_at','pk']
        verbose_name='Сообщение'
        verbose_name_plural='Сообщения'
    def __str__(self): return self.body[:60]
