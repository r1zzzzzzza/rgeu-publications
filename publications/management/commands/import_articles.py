from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from publications.models import Department, Profile, Publication, current_year


# Publisher records link directly to the indexed items. Categories from
# https://1economic.ru/journals/vinec and https://1economic.ru/journals/eo
# https://1economic.ru/lib/124422, /126805, /126827
ARTICLES = [
    (88906547, 2025, 'Вопросы инновационной экономики, т. 15, № 4, с. 1121–1136',
     'Ведущие страны и территории мира – реципиенты китайских исходящих прямых иностранных инвестиций в контексте реализации стратегической инициативы «Один пояс, один путь» по итогам 2024 года',
     'Авторы рассматривают географию прямых инвестиций Китая и выделяют крупнейших получателей капитала по итогам 2024 года.', True),
    (92344447, 2026, 'Экономические отношения, т. 16, № 3, с. 677–690',
     'Отраслевая структура китайских исходящих прямых иностранных инвестиций в контексте реализации инициативы «Пояса и пути»',
     'Работа посвящена распределению китайских прямых инвестиций по отраслям экономики стран, участвующих в инициативе «Пояса и пути».', True),
    (93468018, 2026, 'Вопросы инновационной экономики, № 3',
     'Роль России во внешних торгово-экономических и инвестиционных связях Китая в современных условиях геоэкономической неопределенности',
     'А. В. Болаев и Э. Д. Рубинская рассматривают место России во внешней торговле Китая и двусторонних инвестиционных связях.', False),
]


def researcher(spin, surname, first, patronymic, department):
    imported = Profile.objects.filter(
        user__username=f'rsue_{surname}_{first}_{patronymic}', user__is_active=False,
        user__last_name=surname, user__first_name=first, patronymic=patronymic,
        department__name=department).first()
    if imported:
        return imported.user
    user, created = User.objects.get_or_create(
        username='spin_' + spin,
        defaults=dict(first_name=first, last_name=surname, is_active=False))
    if created:
        user.set_unusable_password()
        user.save(update_fields=['password'])
        Profile.objects.create(user=user, patronymic=patronymic,
                               department=Department.objects.get(name=department))
    elif user.last_name != surname or user.first_name != first or not hasattr(user, 'profile'):
        raise CommandError('Проверьте профиль ' + spin)
    return user


class Command(BaseCommand):
    help = 'Добавить проверенные статьи РГЭУ из eLIBRARY без дубликатов'

    @transaction.atomic
    def handle(self, **options):
        bolaev = researcher('3886-1740', 'Болаев', 'Араша', 'Валериевич', 'Маркетинга и рекламы')
        rubinskaya = researcher('8233-0500', 'Рубинская', 'Этери', 'Девисовна',
                                 'Мировой экономики и международных отношений')
        count = 0
        for item, year, journal, title, abstract, joint in ARTICLES:
            source = f'https://elibrary.ru/item.asp?id={item}'
            if year > min(2026, current_year()) or Publication.objects.filter(source=source).exists():
                continue
            if Publication.objects.filter(title=title, year=year).exists():
                continue
            # In the third article Bolaev represents another university.
            author, other = (bolaev, rubinskaya) if joint else (rubinskaya, bolaev)
            article = Publication(author=author, department=author.profile.department,
                                  coauthors=other.profile.full_name, source=source,
                                  title=title, year=year, abstract=abstract, journal=journal,
                                  kind='article', vak='k2', rinc='yes', status='published')
            article.full_clean()
            article.save()
            if joint:
                article.other_departments.add(other.profile.department)
            count += 1
        self.stdout.write(f'Добавлено статей: {count}')
