from django.apps import AppConfig


class ChConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'ch'
    
    def ready(self):
        import ch.signals  # تحميل signals