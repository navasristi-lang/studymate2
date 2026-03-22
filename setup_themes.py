import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'studymate.settings')
django.setup()

from core.models import Theme

def create_default_themes():
    themes = [
        {
            'name': 'Ocean Blue',
            'price': 49.00,
            'primary_color': '#0D3B66',
            'accent_color': '#FAD02C',
            'bg_color': '#F0F7FF',
            'description': 'A calm ocean-inspired blue theme with golden accents.',
            'is_default': False,
        },
        {
            'name': 'Forest Green',
            'price': 49.00,
            'primary_color': '#1B4332',
            'accent_color': '#52B788',
            'bg_color': '#F0FFF4',
            'description': 'Fresh and earthy green theme inspired by nature.',
            'is_default': False,
        },
        {
            'name': 'Sunset Orange',
            'price': 69.00,
            'primary_color': '#7B2D00',
            'accent_color': '#FF8C00',
            'bg_color': '#FFF8F0',
            'description': 'Warm sunset tones – energetic and vibrant.',
            'is_default': False,
        },
        {
            'name': 'Midnight Purple',
            'price': 79.00,
            'primary_color': '#2D0057',
            'accent_color': '#BF5FFF',
            'bg_color': '#F8F0FF',
            'description': 'Deep midnight purple with electric violet accents.',
            'is_default': False,
        },
        {
            'name': 'Cherry Blossom',
            'price': 99.00,
            'primary_color': '#6B1A3A',
            'accent_color': '#FF85A1',
            'bg_color': '#FFF0F5',
            'description': 'Soft and elegant pink theme — spring vibes!',
            'is_default': False,
        },
        {
            'name': 'Dark Mode Pro',
            'price': 129.00,
            'primary_color': '#E0E0E0',
            'accent_color': '#FFD600',
            'bg_color': '#121212',
            'description': 'A sleek dark mode experience with yellow highlights.',
            'is_default': False,
        },
    ]

    for t in themes:
        obj, created = Theme.objects.get_or_create(name=t['name'], defaults=t)
        if created:
            print(f"Created theme: {t['name']}")
        else:
            print(f"Theme already exists: {t['name']}")

if __name__ == '__main__':
    create_default_themes()
    print("\nDefault themes created successfully!")
    print("\nNow run the following commands to set up STUDYMATE:")
    print("  python manage.py makemigrations")
    print("  python manage.py migrate")
    print("  python manage.py createsuperuser")
    print("  python setup_themes.py")
    print("  python manage.py runserver")
