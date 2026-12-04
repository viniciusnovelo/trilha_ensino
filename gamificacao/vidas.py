"""Regeneração, registro atômico de respostas e consumo de vidas."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import PerfilUsuario, TentativaFase, RespostaTentativa, ProgressoFase


INTERVALO_REGENERACAO = timedelta(minutes=30)


def sincronizar_regeneracao(perfil, agora=None):
    """Atualiza o saldo de corações usando exclusivamente o relógio do servidor.

    Deve ser chamada com o perfil bloqueado por select_for_update() quando
    houver concorrência de escrita. Retorna o perfil atualizado.
    """
    agora = agora or timezone.now()
    alterados = []

    if perfil.vidas >= perfil.VIDAS_MAXIMAS:
        if perfil.proxima_vida_em is not None:
            perfil.proxima_vida_em = None
            alterados.append("proxima_vida_em")
    elif perfil.proxima_vida_em is None:
        perfil.proxima_vida_em = agora + INTERVALO_REGENERACAO
        alterados.append("proxima_vida_em")
    elif agora >= perfil.proxima_vida_em:
        ciclos = int((agora - perfil.proxima_vida_em) // INTERVALO_REGENERACAO) + 1
        perfil.vidas = min(perfil.VIDAS_MAXIMAS, perfil.vidas + ciclos)
        alterados.append("vidas")
        if perfil.vidas >= perfil.VIDAS_MAXIMAS:
            perfil.proxima_vida_em = None
        else:
            perfil.proxima_vida_em += ciclos * INTERVALO_REGENERACAO
        alterados.append("proxima_vida_em")

    if alterados:
        perfil.save(update_fields=list(dict.fromkeys(alterados)))
    return perfil


def estado_vidas(perfil, agora=None):
    """Retorna saldo e tempo restante para a próxima recuperação."""
    agora = agora or timezone.now()
    segundos = 0
    if perfil.vidas < perfil.VIDAS_MAXIMAS and perfil.proxima_vida_em:
        segundos = max(0, int((perfil.proxima_vida_em - agora).total_seconds()))
    return {
        "vidas": perfil.vidas,
        "vidas_maximas": perfil.VIDAS_MAXIMAS,
        "proxima_vida_em": (
            perfil.proxima_vida_em.isoformat()
            if perfil.proxima_vida_em else None
        ),
        "segundos_para_proxima_vida": segundos,
    }


@transaction.atomic
def obter_perfil_com_vidas_atualizadas(usuario):
    """Busca o perfil com bloqueio e sincroniza a regeneração pendente."""
    perfil, _ = PerfilUsuario.objects.get_or_create(usuario=usuario)
    perfil = PerfilUsuario.objects.select_for_update().get(pk=perfil.pk)
    return sincronizar_regeneracao(perfil)


@transaction.atomic
def registrar_resposta_com_vida(attempt, question, defaults, consumir_vida=True, request_key=None):
    """Registra uma resposta uma única vez por questão/tentativa.

    Requisições repetidas retornam o registro existente e nunca descontam
    uma segunda vida. O saldo é atualizado no servidor sob bloqueio de linha.
    """
    tentativa = TentativaFase.objects.select_for_update().get(pk=attempt.pk)
    perfil = PerfilUsuario.objects.select_for_update().get(pk=tentativa.perfil_id)
    sincronizar_regeneracao(perfil)

    if request_key:
        resposta_repetida = RespostaTentativa.objects.filter(
            request_key=request_key
        ).first()
        if resposta_repetida:
            return resposta_repetida, perfil.vidas, False, False

    resposta_anterior = RespostaTentativa.objects.filter(
        tentativa=tentativa, questao=question
    ).order_by("-respondida_em", "-id").first()
    if consumir_vida and ProgressoFase.objects.filter(
        perfil_id=perfil.pk, fase_id=tentativa.fase_id, concluida=True
    ).exists():
        consumir_vida = False
    if resposta_anterior and resposta_anterior.correta:
        return resposta_anterior, perfil.vidas, False, False

    if consumir_vida and perfil.vidas <= 0:
        return None, perfil.vidas, False, True

    resposta = RespostaTentativa.objects.create(
        tentativa=tentativa, questao=question,
        **({"request_key": request_key} if request_key else {}),
        **defaults
    )
    if consumir_vida and not resposta.correta:
        perfil.vidas -= 1
        campos = ["vidas"]
        if perfil.vidas < perfil.VIDAS_MAXIMAS and perfil.proxima_vida_em is None:
            perfil.proxima_vida_em = timezone.now() + INTERVALO_REGENERACAO
            campos.append("proxima_vida_em")
        perfil.save(update_fields=campos)
    return resposta, perfil.vidas, True, False
