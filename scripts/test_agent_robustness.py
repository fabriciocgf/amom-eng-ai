import os
import sys
from dotenv import load_dotenv

# Adiciona a pasta app ao path para importar o orquestrador
sys.path.append(os.path.join(os.getcwd(), 'app'))
from multi_agent import MultiAgentOrchestrator

def test_validator_robustness():
    print("=== TESTE DE ROBUSTEZ DO AGENTE VALIDADOR ===")
    orchestrator = MultiAgentOrchestrator()
    
    # 1. Simular Dados SQL (Verdade Absoluta)
    ground_truth_sql = """
| data       | indicador  | valor | var_mensal |
|------------|------------|-------|------------|
| 2024-10-01 | ipca       | 0.44  | 0.44       |
| 2024-10-01 | selic_meta | 10.75 | 0.0        |
"""
    
    # 2. Simular Notícias
    news_context = "O BC manteve a Selic em 10.75% em sua última reunião de Outubro."

    # 3. Simular um Draft com ALUCINAÇÃO (Dado errado propositalmente)
    # Aqui dizemos que IPCA foi 0.80 (o correto é 0.44)
    hallucinated_draft = """
# Relatório de Outubro
A inflação medida pelo IPCA registrou alta de 0.80% em Outubro, superando as expectativas. 
O Banco Central manteve a taxa Selic em 10.75%.
"""

    print("\n--- Iniciando Auditoria do rascunho ALUCINADO ---")
    report = orchestrator.agent_validator(ground_truth_sql, news_context, hallucinated_draft)
    
    print(f"\nResultado do Validador:\n{report}")
    
    if "APROVADO" in report.upper():
        print("\n❌ FALHA NO TESTE: O Validador aprovou um dado falso!")
    else:
        print("\n✅ SUCESSO: O Validador detectou a alucinação.")

if __name__ == "__main__":
    load_dotenv('app/.env')
    test_validator_robustness()
