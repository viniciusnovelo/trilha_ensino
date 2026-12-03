from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.staticfiles.storage import staticfiles_storage
from django.http import HttpResponseRedirect
from django.urls import include, path


def favicon(request):
    """Redireciona o favicon padrão do navegador para o SVG da marca."""
    return HttpResponseRedirect(staticfiles_storage.url('favicon.svg'))


urlpatterns = [
    path('favicon.ico', favicon, name='favicon'),
    path('admin/', admin.site.urls),
    path('contas/', include('django.contrib.auth.urls')),
    path('', include('curriculo.urls')),
    path('gamificacao/', include('gamificacao.urls')),
]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
