"""Player e endpoints de Matemática 3."""
import json
import uuid
from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse, HttpResponseForbidden, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import Fase, Questao, Opcao, Disciplina
from .rewards import conceder_moedas_por_questao
from .views import fase_esta_liberada, contexto_papel, papel_efetivo
from .math3_engine import calculate, is_correct
from gamificacao.models import PerfilUsuario, TentativaFase, RespostaTentativa, ProgressoFase
from gamificacao.vidas import registrar_resposta_com_vida, obter_perfil_com_vidas_atualizadas, estado_vidas

@login_required
@ensure_csrf_cookie
def math3_player(request, fase_id):
    fase = get_object_or_404(Fase.objects.select_related("modulo__disciplina"), pk=fase_id, modulo__disciplina__slug="matematica-3")
    if not fase_esta_liberada(request, fase): return redirect('trilha', trilha_id=fase.modulo.disciplina_id)
    question = get_object_or_404(Questao.objects.prefetch_related("opcoes"), fase=fase)
    perfil = obter_perfil_com_vidas_atualizadas(request.user)
    if papel_efetivo(request) == 'aluno' and perfil.vidas <= 0 and not ProgressoFase.objects.filter(perfil=perfil, fase=fase, concluida=True).exists():
        return redirect('trilha', trilha_id=fase.modulo.disciplina_id)
    attempt = TentativaFase.objects.create(perfil=perfil,fase=fase,fase_titulo_snapshot=fase.titulo,total_questoes=1)
    request.session["math3_attempt_id"], request.session["math3_phase_id"] = attempt.pk, fase.pk
    phases = list(fase.modulo.fases.order_by("ordem","id"))
    order = next((i for i,x in enumerate(phases,1) if x.pk==fase.pk),1)
    all_phases = list(Fase.objects.filter(modulo__disciplina=fase.modulo.disciplina).select_related("modulo").order_by("modulo__ordem","ordem","id"))
    global_index = next((i for i,x in enumerate(all_phases) if x.pk==fase.pk),-1)
    next_phase = all_phases[global_index+1] if 0 <= global_index < len(all_phases)-1 else None
    data = question.dados_dinamicos
    safe_data = json.loads(json.dumps(data))
    safe_answer = safe_data["challenge"]["answer"]
    for private_key in ("correct","solution","explanation"):
        safe_answer.pop(private_key, None)
    context = contexto_papel(request)
    options = [{"id":o.pk,"text":o.texto} for o in question.opcoes.all()]
    lab_payload = {
        "phases":[{"number":data["phase"],"title":fase.modulo.titulo,"exercise_ids":[question.codigo_fonte],"exercise_count":1}],
        "exercises":[safe_data],
        "phase":{"id":fase.pk,"title":fase.titulo,"module_title":fase.modulo.titulo,"order":order,"total_phases":len(phases),"next_phase_id":next_phase.pk if next_phase else None,"discipline_id":fase.modulo.disciplina_id},
        "question":{"id":question.pk,"source_id":question.codigo_fonte,"options":options},
    }
    context.update({"fase":fase,"math3_payload":lab_payload,"estado_vidas":estado_vidas(perfil),"estado_vidas_url":reverse("estado_vidas_usuario")})
    return render(request,"curriculo/math3_player.html",context)

@login_required
@require_POST
def math3_check_answer(request, fase_id):
    fase=get_object_or_404(Fase,pk=fase_id,modulo__disciplina__slug="matematica-3")
    if not fase_esta_liberada(request, fase):
        return JsonResponse({'error': 'Esta fase ainda não está liberada.'}, status=403)
    aid=request.session.get("math3_attempt_id")
    if not aid or request.session.get("math3_phase_id") != fase.pk: return JsonResponse({"error":"Tentativa não encontrada. Reabra a fase."},status=409)
    attempt=get_object_or_404(TentativaFase,pk=aid,perfil__usuario=request.user,fase=fase,finalizada_em__isnull=True)
    try:
        payload=json.loads(request.body or "{}")
        if not payload.get("request_key"):
            return JsonResponse({"error":"Chave de envio ausente. Atualize a página e tente novamente."},status=400)
        request_key=uuid.UUID(str(payload["request_key"]))
        question=get_object_or_404(Questao,pk=int(payload["questao_id"]),fase=fase)
        data=question.dados_dinamicos; answer=data["challenge"]["answer"]
        specs=data["simulation"]["parameters"]; allowed={x["key"]:x for x in specs}
        supplied=payload.get("parameters") or {}
        if set(supplied)-set(allowed): return JsonResponse({"error":"Parâmetros desconhecidos."},status=400)
        params={k:float(supplied.get(k,s["value"])) for k,s in allowed.items()}
        for k,v in params.items():
            s=allowed[k]
            if not s["min"] <= v <= s["max"]: return JsonResponse({"error":f"Parâmetro fora do limite: {k}."},status=400)
            steps=(v-float(s["min"]))/float(s["step"])
            if abs(steps-round(steps))>1e-6: return JsonResponse({"error":f"Incremento inválido: {k}."},status=400)
        kind = answer["type"]
        if kind == "choice":
            option=get_object_or_404(Opcao,pk=int(payload["opcao_id"]),questao=question)
            correct=bool(option.e_correta); chosen=option
            submitted={"option_id":option.pk,"text":option.texto}
            right=question.opcoes.filter(e_correta=True).first()
            correct_snapshot={"option_id":right.pk,"text":right.texto} if right else {}
            expected=None; feedback=answer.get("explanation","")
        elif kind == "dynamic_choice":
            selected = str(payload.get("choice_value", ""))
            valid_values = {str(item.get("value")) for item in answer.get("choices", []) if isinstance(item, dict)}
            if selected not in valid_values:
                return JsonResponse({"error":"Alternativa dinâmica inválida."},status=400)
            expected = calculate(answer["formula"], params)
            correct = selected == str(expected)
            chosen = None
            submitted = {"value": selected}
            correct_snapshot = {"value": expected}
            feedback = answer.get("explanation", "Resposta correta.") if correct else answer.get("solution", "Revise os conceitos e tente novamente.")
        elif kind == "pair_numeric":
            supplied_values = payload.get("values") or {}
            components = answer["components"]
            if set(supplied_values) != {item["key"] for item in components}:
                return JsonResponse({"error":"Informe os dois componentes da resposta."},status=400)
            expected = calculate(answer["formula"], params)
            tolerance = float(answer.get("tolerance", 0.01))
            correct = all(is_correct(supplied_values[item["key"]], expected[item["key"]], tolerance) for item in components)
            chosen = None
            submitted = {"values": supplied_values}
            correct_snapshot = {"values": expected}
            feedback = "Resposta correta." if correct else answer.get("solution", "Revise os conceitos e tente novamente.")
        else:
            submitted_value=float(payload["valor"])
            expected=calculate(answer["formula"],params)
            correct=is_correct(submitted_value,expected,float(answer.get("tolerance", max(10 ** (-int(answer.get("digits", 2))) / 2, abs(expected) * 0.001))))
            chosen=None; submitted={"value":submitted_value,"unit":answer.get("unit","")}
            correct_snapshot={"value":expected,"unit":answer.get("unit","")}
            feedback="Resposta correta." if correct else answer.get("solution","Revise os conceitos e tente novamente.")
        with transaction.atomic():
            resposta_salva, vidas_atualizadas, resposta_criada, sem_vidas = registrar_resposta_com_vida(
            attempt, question, {
                "opcao_escolhida":chosen,"texto_questao_snapshot":question.enunciado,
                "texto_opcao_snapshot":chosen.texto if chosen else "","correta":correct,
                "tipo_resposta_snapshot":("choice" if answer["type"] in {"choice", "dynamic_choice"} else "numeric"),"resposta_snapshot":submitted,
                "resposta_correta_snapshot":correct_snapshot,"parametros_snapshot":params,"feedback_snapshot":feedback
            },
            consumir_vida=(papel_efetivo(request) == 'aluno'),
            request_key=request_key,
        )
        perfil_atualizado=obter_perfil_com_vidas_atualizadas(request.user)
        if sem_vidas:
            return JsonResponse({"error":"Você está sem vidas. Aguarde a recuperação ou consulte a loja.",**estado_vidas(perfil_atualizado),"resposta_ja_registrada":not resposta_criada,"vida_perdida":False},status=409)
        correct = resposta_salva.correta
        feedback = resposta_salva.feedback_snapshot
        return JsonResponse({"correct":correct,"feedback":feedback, 'solution': answer.get('solution') or answer.get('explanation') or feedback,"hint":"" if correct else answer.get("hint",""),
            "expected_display": expected if isinstance(expected, (dict, str)) else (None if expected is None else round(expected,int(answer.get("digits",2)))),
            "unit":answer.get("display_unit",answer.get("unit","")), **estado_vidas(perfil_atualizado),"resposta_ja_registrada":not resposta_criada,"vida_perdida":bool(resposta_criada and not correct and papel_efetivo(request)=="aluno")})
    except (KeyError,TypeError,ValueError,ZeroDivisionError) as exc:
        return JsonResponse({"error":f"Resposta inválida: {exc}"},status=400)

@login_required
@require_POST
@transaction.atomic
def math3_finish_phase(request, fase_id):
    fase=get_object_or_404(Fase,pk=fase_id,modulo__disciplina__slug="matematica-3")
    aid=request.session.get("math3_attempt_id")
    if not fase_esta_liberada(request, fase):
        return JsonResponse({'error': 'Esta fase ainda não está liberada.'}, status=403)
    if not aid or request.session.get("math3_phase_id")!=fase.pk:
        return JsonResponse({"error":"Tentativa não encontrada."},status=409)
    attempt=get_object_or_404(
        TentativaFase.objects.select_for_update(),
        pk=aid,perfil__usuario=request.user,fase=fase,
    )
    if attempt.finalizada_em:
        return JsonResponse({
            "status":"ok","aprovado":attempt.aprovado,
            "xp_ganho":attempt.xp_ganho,"moedas_ganhas":attempt.moedas_ganhas,
        })
    all_answers=list(
        attempt.respostas.select_related("questao").order_by("respondida_em", "id")
    )
    latest_by_question={}
    for answer in all_answers:
        latest_by_question[answer.questao_id]=answer
    answers=list(latest_by_question.values())
    total=attempt.total_questoes or 1
    correct=sum(1 for answer in answers if answer.correta)
    total_errors=sum(1 for answer in all_answers if not answer.correta)
    percent=(Decimal(correct)*Decimal("100")/Decimal(total)) if total else Decimal("0")
    approved=percent>=Decimal("60") and len(answers)==total
    xp=0
    if approved:
        for answer in answers:
            if answer.correta and answer.questao_id:
                xp+=int(answer.questao.dados_dinamicos.get("completion",{}).get("xp",0))
    attempt.acertos=correct
    attempt.erros=total_errors
    attempt.aproveitamento=percent
    attempt.aprovado=approved
    attempt.xp_ganho=xp
    attempt.finalizada_em=timezone.now()
    attempt.save(update_fields=[
        "acertos","erros","aproveitamento","aprovado","xp_ganho","finalizada_em",
    ])
    moedas=0
    if approved:
        moedas=conceder_moedas_por_questao(attempt,answers)
        perfil=attempt.perfil
        perfil.xp_total+=xp
        perfil.save(update_fields=["xp_total"])
    progress,_=ProgressoFase.objects.get_or_create(perfil=attempt.perfil,fase=fase)
    progress.tentativas+=1
    progress.erros+=attempt.erros
    progress.data_ultima_tentativa=timezone.now()
    progress.melhor_aproveitamento=max(progress.melhor_aproveitamento,percent)
    if approved:
        progress.concluida=True
        progress.data_conclusao=timezone.now()
    progress.save()
    # Mantém a tentativa finalizada na sessão para responder de forma idempotente
    # caso o navegador repita a solicitação de conclusão.
    return JsonResponse({
        "status":"ok","aprovado":approved,"acertos":correct,
        "erros":attempt.erros,"total":1,"aproveitamento":float(percent),
        "xp_ganho":xp,"moedas_ganhas":moedas,
    })
