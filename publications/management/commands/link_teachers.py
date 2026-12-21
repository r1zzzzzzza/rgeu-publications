import json
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from publications.models import Department, Faculty, Profile, Publication


# Ручное сопоставление по списку РГЭУ https://rsue.ru/sveden/struct/
# и страницам кафедр. Только перечисленные ID eLIBRARY.
STAFF = [
    ('Евлахова Юлия Сергеевна', 'Финансового мониторинга и финансовых рынков', [93612476]),
    ('Вовченко Наталья Геннадьевна', 'Финансов', [93490257, 93728490]),
    ('Садченкова Дарья Юрьевна', 'Финансов', [93490257, 93728490]),
    ('Щербаков Сергей Михайлович', 'Информационных систем и прикладной информатики', [89122419]),
    ('Хахонова Наталья Николаевна', 'Бухгалтерского учета и контроллинга', [93547560, 93547556]),
    ('Синюк Татьяна Юрьевна', 'Антикризисное и корпоративное управление', [91776167]),
    ('Мишурова Ирина Владимировна', 'Антикризисное и корпоративное управление', [91776167]),
    ('Богатая Ирина Николаевна', 'Аудита', [93739894]),
    ('Евстафьева Елена Михайловна', 'Налоги и налогообложение', [93739894]),
    ('Украинцев Вадим Борисович', 'Государственное, муниципальное управление и экономическая безопасность',
     [93552750, 93490257, 91296273]),
    ('Семенюта Ольга Гетовна', 'Банковского дела', [91296273]),
    ('Рубинская Этери Девисовна', 'Мировой экономики и международных отношений', [91296273]),
]


def assignments():
    for name, department, ids in STAFF:
        yield name, department, ids, '', '', True, ''
    path = Path(__file__).resolve().parents[2] / 'elibrary_staff.json'
    for row in json.loads(path.read_text(encoding='utf8')):
        yield row['name'], row['department'], row['items'], row['faculty'], row.get('position', ''), row.get('is_teacher', True), row.get('branch', '')


class Command(BaseCommand):
    help = 'Связать преподавателей с загруженными работами РГЭУ'

    @transaction.atomic
    def handle(self, **options):
        for name, department, ids, branch_faculty, position, is_teacher, branch in assignments():
            last, first, middle = name.split()
            short = f'{last} {first[0]}.{middle[0]}.'
            for item in ids:
                work = Publication.objects.filter(source=f'https://elibrary.ru/item.asp?id={item}').first()
                if not work:
                    continue
                authors = ' '.join(work.byline.split()).removesuffix(' и др.').split(', ')
                if short not in authors:
                    raise CommandError(f'Проверьте автора {short} в записи {item}')
                if branch_faculty:
                    faculty, _ = Faculty.objects.get_or_create(name=branch_faculty, branch=branch)
                    dep, _ = Department.objects.get_or_create(name=department, faculty=faculty)
                else:
                    dep = Department.objects.get(name=department) if department else None
                try:
                    profile = Profile.objects.get(user__last_name=last, user__first_name=first,
                                                  patronymic=middle)
                except Profile.DoesNotExist:
                    user = User.objects.create_user(username='rsue_' + name.replace(' ', '_'),
                                                    first_name=first, last_name=last, is_active=False)
                    profile = Profile.objects.create(user=user, patronymic=middle, department=dep,
                                                     position=position, is_teacher=is_teacher,
                                                     standalone_branch=branch if not dep else '')
                if dep and not profile.department_id:
                    profile.department = dep
                    profile.save(update_fields=['department'])
                work.contributors.add(profile)
                if not dep:
                    continue
                if not work.department_id:
                    work.department = dep
                    work.save(update_fields=['department'])
                elif work.department_id != dep.pk:
                    work.other_departments.add(dep)
