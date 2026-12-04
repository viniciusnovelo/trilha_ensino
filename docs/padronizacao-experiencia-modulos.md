# Padronização de experiência e jogabilidade — Papert

**Branch de trabalho:** `feat/modulo3-fisica`  
**Referência de produto:** Física 1 (`physics_player.html` + `physics_views.py`)  
**Primeiro piloto:** Matemática 1  
**Escopo posterior:** Matemática 2 e 3; Química 1, 2 e 3; validação dos conteúdos de Física 2 e 3 no player compartilhado.

## 1. Objetivo

Estabelecer uma experiência única de jogo para todos os módulos. Física 1 é a referência de estrutura, apresentação e sequência de estados. A padronização não deve remover recursos pedagógicos específicos de cada disciplina.

O resultado esperado é que o aluno reconheça a mesma interface e as mesmas regras de interação independentemente da matéria.

## 2. Contrato visual

A referência é a composição de Física 1:

- Fundo escuro com gradiente e paleta azul-marinho.
- Cabeçalho superior persistente, com marca, retorno à trilha, nome do módulo e HUD.
- HUD com XP, moedas, cinco corações individualizados e temporizador da próxima vida.
- Barra de progresso da fase abaixo do cabeçalho.
- Conteúdo em dois painéis: simulação/contexto à esquerda e desafio/resposta à direita.
- Painéis, cenas, parâmetros, resultados e controles com a mesma linguagem visual, bordas, raios, espaçamentos e hierarquia.
- Feedback, modais, botões e estados de carregamento com a mesma identidade.
- Responsividade equivalente em telas menores e respeito a `prefers-reduced-motion`.

As opções de tema e aparência do perfil devem continuar funcionando. O tema padrão dos players deve ser o de Física 1; temas escolhidos pelo aluno devem continuar sendo aplicados.

## 3. Contrato de abertura da fase

1. Validar autenticação, disponibilidade da fase e permissão de acesso.
2. Sincronizar a regeneração de vidas no servidor antes de decidir se o aluno pode entrar.
3. Se o aluno não tiver vidas e a fase ainda não estiver concluída, impedir a entrada e encaminhar para a trilha com informação clara sobre recuperação.
4. Criar ou recuperar a tentativa de acordo com as regras já adotadas pelo player de referência, evitando tentativas duplicadas por reabertura acidental.
5. Carregar o conteúdo específico da questão sem expor fórmula, resposta correta ou outros dados privados ao cliente.
6. Renderizar HUD, progresso, painéis e introdução animada da missão.

## 4. Contrato de envio e validação

- O aluno pode interagir com a simulação e seus controles específicos antes de enviar.
- Ao enviar, desabilitar controles de submissão e indicar processamento.
- O servidor é a autoridade para validar resposta, parâmetros, limites e incrementos.
- Cada envio deve ter uma chave idempotente única. Repetir a mesma requisição não pode criar uma segunda resposta nem consumir outra vida.
- Erros de validação técnica (payload inválido, parâmetro fora do limite, falha de rede) não devem ser apresentados como erro conceitual do aluno nem consumir vida.
- Respostas já corretas não podem ser substituídas por novas tentativas.

## 5. Estado de resposta incorreta

Sequência de referência:

1. Servidor registra a resposta incorreta e consome exatamente uma vida para aluno.
2. Resposta retorna saldo atualizado, temporizador, indicação inequívoca de vida perdida e estado de idempotência.
3. HUD atualiza os corações e destaca o coração perdido.
4. Sobreposição de perda de vida apresenta a animação e a mensagem de erro de Física 1.
5. Feedback da questão apresenta estado incorreto, dica e orientação para tentar novamente.
6. A simulação permanece no mesmo contexto; a retentativa não recarrega a página.
7. Ao acionar “Tentar novamente”, limpar somente os campos/seleções da resposta e estados transitórios, preservar parâmetros e estado pedagógico da simulação conforme a regra da questão e reapresentar a introdução da missão.
8. Se o saldo chegar a zero, apresentar o modal de vidas esgotadas e bloquear novos envios até a recuperação ou outra regra de acesso já existente.

Não consumir vida para professores, erros técnicos, requisições repetidas ou respostas já registradas.

## 6. Estado de resposta correta

1. Servidor registra o acerto sem consumir vida.
2. Bloquear novo envio daquela questão.
3. Atualizar o HUD com o estado atual de vidas.
4. Apresentar feedback positivo, explicação e resultado calculado quando aplicável.
5. Apresentar a celebração de acerto no mesmo padrão de Física 1.
6. Liberar a ação de continuar.
7. Ao continuar, avançar para a próxima questão ou permitir finalizar a fase, conforme a estrutura pedagógica do módulo.

## 7. Conclusão da fase e recompensas

- A finalização deve ser idempotente: múltiplos cliques ou reenvios não podem conceder XP, moedas ou progresso em duplicidade.
- Calcular acertos, erros, aproveitamento e aprovação usando uma regra comum.
- Exibir o mesmo modal de resumo com resultado, XP e moedas.
- Registrar progresso e desbloqueios de forma consistente.

**Decisão que exige validação funcional antes de replicar:** a implementação atual de Física 1 chama a concessão de moedas mesmo quando a fase não é aprovada, embora a função só recompense questões corretas. Matemática 1 condiciona a concessão à aprovação. Não replicar silenciosamente uma regra de recompensa possivelmente indesejada; o piloto deve testar e explicitar a regra escolhida. O XP de Física 1 é calculado a partir dos valores de conclusão das questões corretas e não usa o mesmo fallback de Matemática 1. O contrato final de XP/moedas será fechado após a verificação das regras de negócio e dos dados reais das fases.

## 8. Requisitos técnicos transversais

- Usar `registrar_resposta_com_vida()` como ponto comum de registro e consumo de vida.
- Enviar `request_key` em todos os players e tratar repetição no servidor.
- Retornar um payload de estado de vidas coerente (`vidas`, `vidas_maximas`, `proxima_vida_em`, `segundos_para_proxima_vida`, `vida_perdida`, `resposta_ja_registrada` quando aplicável).
- Reutilizar componentes compartilhados para introdução da missão, HUD/vidas, feedback e resumo de recompensa sempre que isso não force acoplamento indevido com a simulação.
- Evitar cópias divergentes de CSS/JS para elementos globais.
- Manter validação de parâmetros e cálculo de respostas no engine específico da disciplina.
- Preservar acessibilidade, CSRF, autenticação, permissões de professor/aluno e proteção dos dados corretos.

## 9. Preservação pedagógica

A padronização não deve alterar:

- Enunciados, alternativas, fórmulas, tolerâncias e respostas corretas.
- Cenas, animações, canvases, controles, parâmetros e resultados específicos.
- Tipos de resposta (alternativa, numérica, pares, múltiplos campos ou outros formatos existentes).
- Regras científicas e validações específicas de cada engine.
- Ordem e progressão pedagógica dos conteúdos.

Apenas a moldura visual e os estados genéricos de interação serão unificados.

## 10. Sequência de trabalho

1. Matemática 1: piloto visual e funcional.
2. Comparar o piloto com Física 1 em abertura, acerto, erro, retentativa, zero vidas, conclusão, recompensa e responsividade.
3. Corrigir divergências antes de replicar.
4. Aplicar a estrutura aos demais módulos de Matemática e Química, preservando os engines.
5. Validar Física 2 e 3 no player compartilhado com dados reais e testar suas cenas/formatos de resposta.
6. Fazer auditoria transversal e testes automatizados/visuais.

## 11. Critérios de aceite do piloto

- Mesma hierarquia visual e organização geral de Física 1 em desktop e mobile.
- HUD com cinco corações e temporizador sincronizado com o servidor.
- Erro consome uma vida uma única vez; acerto não consome vida.
- Requisição repetida não duplica resposta, vida, XP, moedas ou progresso.
- Retentativa não recarrega a página e preserva a simulação de acordo com a regra definida.
- Acerto apresenta explicação e celebração antes de avançar.
- Zero vidas bloqueia novos envios e apresenta o estado correto.
- Conclusão e recompensa são consistentes e idempotentes.
- Conteúdo pedagógico e funcionamento do engine de Matemática 1 permanecem intactos.
- Testes de servidor e validação visual em navegador documentados separadamente.
