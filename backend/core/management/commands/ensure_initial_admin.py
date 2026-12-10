import os
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.password_validation import validate_password
from core.models import User

class Command(BaseCommand):
    help='Creates the first super administrator only when both explicit bootstrap values are set.'
    def handle(self,*args,**options):
        username=os.getenv('INITIAL_ADMIN_USERNAME','').strip()
        password=os.getenv('INITIAL_ADMIN_PASSWORD','')
        if not username and not password:
            self.stdout.write('Bootstrap admin not configured; no default credentials created.')
            return
        if not username or not password:
            raise CommandError('INITIAL_ADMIN_USERNAME va INITIAL_ADMIN_PASSWORD ikkalasi ham berilishi kerak.')
        existing=User.objects.filter(username=username).first()
        if existing:
            if not existing.is_superuser or existing.role!=User.Role.SUPER_ADMIN:
                raise CommandError(f'{username} mavjud, ammo super administrator emas. Boshqa bootstrap username tanlang.')
            self.stdout.write(f'{username} allaqachon mavjud; o‘zgartirish kiritilmadi.')
            return
        try:validate_password(password)
        except Exception as exc:raise CommandError(f'Boshlang‘ich parol siyosatga mos emas: {exc}')
        user=User.objects.create_superuser(username=username,password=password,role=User.Role.SUPER_ADMIN)
        self.stdout.write(self.style.SUCCESS(f'Super administrator yaratildi: {user.username}'))
