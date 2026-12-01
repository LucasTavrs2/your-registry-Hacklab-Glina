"""Rotas do núcleo do Cartório Digital.

URL routes of the Digital Registry core.
"""
from django.urls import path

from cartorio import views

urlpatterns = [
    # Porta de entrada: a escolha entre o Portal de Sucessão e o Painel da Instituição.
    # Front door: the choice between the Succession Portal and the Institution Panel.
    path("", views.entrada, name="entrada"),
    path("perfis/", views.inicio, name="inicio"),
    path("entrar/<str:username>/", views.entrar_como, name="entrar_como"),
    path("sair/", views.sair, name="sair"),
    path("painel/", views.painel, name="painel"),
    # RF1: cadastro de beneficiários do titular.
    # RF1: the holder's beneficiary registration.
    path("cadastro/", views.cadastro, name="cadastro"),
    path("cadastro/alterar/", views.cadastro_editar, name="cadastro_editar"),
    path("cadastro/versao/<int:numero>/", views.cadastro_versao, name="cadastro_versao"),
    # RF13: troca das pessoas de confiança, sem refazer o cadastro.
    # RF13: replacement of the trusted people, without redoing the registration.
    path("cadastro/confianca/", views.cadastro_confianca, name="cadastro_confianca"),
    # RF2: comunicação do evento, casos e caixa de saída simulada.
    # RF2: event report, cases and simulated outbox.
    path("comunicar/", views.comunicar_evento, name="comunicar_evento"),
    path("recebi-um-aviso/", views.recebi_aviso, name="recebi_aviso"),
    path("casos/", views.casos, name="casos"),
    path("caso/<str:codigo>/", views.caso, name="caso"),
    path("caso/<str:codigo>/pedido/<int:pedido_id>/iniciar/", views.pedido_iniciar, name="pedido_iniciar"),
    path("caixa-de-saida/", views.caixa_saida, name="caixa_saida"),
    # RF6: trilha de auditoria com hash encadeado, para o auditor.
    # RF6: audit trail with chained hash, for the auditor.
    path("trilha/", views.trilha_auditoria, name="trilha_auditoria"),
    # RF3: verificação do beneficiário, com documentos simulados.
    # RF3: beneficiary verification, with simulated documents.
    path("caso/<str:codigo>/pedido/<int:pedido_id>/verificacao/", views.verificacao, name="verificacao"),
    path("caso/<str:codigo>/pedido/<int:pedido_id>/documento/", views.documento_enviar, name="documento_enviar"),
    path("caso/<str:codigo>/pedido/<int:pedido_id>/concluir/", views.verificacao_concluir,
         name="verificacao_concluir"),
    # RF4: confirmação do evento pelas pessoas de confiança.
    # RF4: confirmation of the event by the trusted people.
    path("caso/<str:codigo>/confirmar/", views.confirmacao, name="confirmacao"),
    # Revisão do analista, quando a regra do país exige.
    # Analyst review, when the country's rule requires it.
    path("caso/<str:codigo>/pedido/<int:pedido_id>/revisao/", views.revisao_registrar, name="revisao_registrar"),
    # RF10: contestação dentro do prazo, decisão do analista e relógio de teste do caso.
    # RF10: contestation within the deadline, the analyst's decision and the case's test clock.
    path("caso/<str:codigo>/pedido/<int:pedido_id>/contestar/", views.contestar_pedido, name="contestar_pedido"),
    path("caso/<str:codigo>/pedido/<int:pedido_id>/contestacao/", views.contestacao_decidir,
         name="contestacao_decidir"),
    path("caso/<str:codigo>/relogio/", views.relogio_adiantar, name="relogio_adiantar"),
    # RF11: escolha entre portabilidade e resgate, com a conta.
    # RF11: choice between portability and redemption, with the calculation.
    path("caso/<str:codigo>/pedido/<int:pedido_id>/saida/", views.saida_escolher, name="saida_escolher"),
    # RF14: cadastro do representante do pedido, pelo assessor.
    # RF14: registration of the request's representative, by the advisor.
    path("caso/<str:codigo>/pedido/<int:pedido_id>/representante/", views.representante_cadastrar,
         name="representante_cadastrar"),
    # RF12: prova de vida do titular e cancelamento do caso.
    # RF12: the holder's proof of life and the cancellation of the case.
    path("caso/<str:codigo>/prova-de-vida/", views.prova_de_vida, name="prova_de_vida"),
    path("caso/<str:codigo>/cancelar/", views.caso_cancelar, name="caso_cancelar"),
    # Reinício dos dados fictícios, só em modo de demonstração.
    # Reset of the fictional data, only in demo mode.
    path("reiniciar/", views.reiniciar_demonstracao, name="reiniciar_demonstracao"),
]
