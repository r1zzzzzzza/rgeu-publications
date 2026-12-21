import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management import call_command
from django.db import transaction

from publications.models import Publication


class Command(BaseCommand):
    help = 'Загрузить записи 9–100 из списка РГЭУ на eLIBRARY от 21.12.2026'

    @transaction.atomic
    def handle(self, **options):
        source = Path(__file__).resolve().parents[2] / 'elibrary_2026.json'
        count = 0
        for data in json.loads(source.read_text(encoding='utf8')):
            if data['year'] > 2026 or not data.get('byline', '').strip():
                continue
            if Publication.objects.filter(source=data['source']).exists():
                continue
            work = Publication(**data, status=Publication.Status.PUBLISHED)
            work.full_clean()
            work.save()
            count += 1
        call_command('link_teachers')
        self.stdout.write(f'Добавлено работ: {count}')
