import pandas as pd
import streamlit as st
import unicodedata
from datetime import datetime
from io import BytesIO

# Senha fixa
senha_correta = "ditre123"

if "acesso_liberado" not in st.session_state:
    st.session_state["acesso_liberado"] = False

# --- TELA DE LOGIN SEGURA ---
if not st.session_state["acesso_liberado"]:
    st.title("🔐 Guardiã dos Dados - Autenticação")
    col_login, _ = st.columns(2)
    with col_login:
        senha = st.text_input("Digite a senha para acessar:", type="password")
        if st.button("Entrar", use_container_width=True):
            if senha == senha_correta:
                st.session_state["acesso_liberado"] = True
                st.rerun()
            else:
                st.error("Senha incorreta! Tente novamente.")

# --- APLICATIVO PRINCIPAL LIBERADO ---
if st.session_state["acesso_liberado"]:

    def normalizar_texto(texto):
        t = str(texto).strip().lower()
        t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
        return " ".join(t.split())

    def tratar_formato_cientifico(valor, eh_cnpj=False):
        s = str(valor).strip()
        if not s or s.lower() == "nan":
            return ""
        if s.endswith('.0'):
            s = s[:-2]
        s_checagem = s.replace(",", ".").lower()
        if 'e+' in s_checagem:
            try:
                s = f"{float(s_checagem):.0f}"
            except Exception:
                pass
        if eh_cnpj:
            s_limpo = s.replace(".", "").replace(",", "").replace("-", "").replace("/", "").strip()
            s = s_limpo.zfill(14) if (s_limpo.isdigit() and len(s_limpo) < 14) else s_limpo
        return s

    def tratar_sei(x):
        return tratar_formato_cientifico(x, eh_cnpj=False)

    def tratar_cnpj(x):
        return tratar_formato_cientifico(x, eh_cnpj=True)

    def converter_percentual(valor):
        if valor is None or str(valor).strip() in ["", "Não informado", "nan", "None"]:
            return 0.0
        s = str(valor).replace("%", "").replace(",", ".").strip()
        try:
            num = float(s)
            if num > 1.0:
                num = num / 100.0
            return max(0.0, min(1.0, num))
        except Exception:
            return 0.0

    def converter_moeda(valor):
        if valor is None or str(valor).strip() in ["", "Não informado", "nan", "None"]:
            return 0.0
        s = str(valor).replace("R$", "").strip()
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        try:
            return float(s)
        except Exception:
            return 0.0

    def converter_data(valor):
        s = str(valor).strip()
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(s[:10], fmt)
            except Exception:
                continue
        return None

    def barra_progresso_colorida(percentual_0_a_100, cor_hex, texto_interno=""):
        largura = max(0.0, min(100.0, float(percentual_0_a_100)))
        html = f"""
        <div style="width: 100%; background-color: #e9ecef; border-radius: 8px; height: 22px; overflow: hidden; margin-bottom: 10px;">
            <div style="width: {largura}%; background-color: {cor_hex}; height: 100%; text-align: center; color: white; font-weight: bold; font-size: 12px; line-height: 22px; transition: width 0.4s ease;">
                {texto_interno}
            </div>
        </div>
        """
        st.markdown(html, unsafe_allow_html=True)

    # CARREGAMENTO TRI-SEGURO ATUALIZADO
    try:
        df = pd.read_csv(
            "convenios.csv",
            sep=",",
            encoding="utf-8-sig",
            dtype={"Instrumento": str},
            converters={
                "Ano": lambda x: str(x).replace(".0", "").strip(),
                "CNPJ": tratar_cnpj,
                "Processo SEI": tratar_sei
            }
        )
    except Exception:
        df = pd.read_csv(
            "convenios.csv",
            sep=";",
            encoding="utf-8-sig",
            dtype={"Instrumento": str},
            converters={
                "Ano": lambda x: str(x).replace(".0", "").strip(),
                "CNPJ": tratar_cnpj,
                "Processo SEI": tratar_sei
            }
        )

    df.columns = df.columns.str.strip()
    mapa_colunas = {normalizar_texto(col): col for col in df.columns}

    # Remove linhas com erro de fórmula (#REF!, #N/D, etc.) ou vazias
    df = df[df["Instrumento"].notna()]
    df = df[~df["Instrumento"].astype(str).str.strip().str.startswith("#")]
    df = df[df["Instrumento"].astype(str).str.strip() != ""]

    def obter_valor(linha_df, nome_coluna, padrao="Não informado"):
        chave = normalizar_texto(nome_coluna)
        col_real = mapa_colunas.get(chave)
        if col_real and col_real in linha_df.columns:
            val = linha_df[col_real].values[0]
            if pd.isna(val) or str(val).strip() == "" or str(val).strip().lower() == "nan":
                return padrao
            return val
        return f"[Coluna '{nome_coluna}' não encontrada]"
# --- FIM DA PARTE 1 ---
    def renderizar_semaforos_diagnostico(linha_df):
        def fmt_brl(v):
            return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

        situacao_geral = str(obter_valor(linha_df, 'Situacao', padrao=""))
        status_exec = str(obter_valor(linha_df, 'Status de Execucao', padrao=""))
        em_exec = ("em execu" in normalizar_texto(status_exec)) or ("em execu" in normalizar_texto(situacao_geral))
        
        val_empenhado = converter_moeda(obter_valor(linha_df, 'Valor Empenhado'))

        val_liberado = converter_moeda(obter_valor(linha_df, 'Valor Liberado'))
        val_ingresso = converter_moeda(obter_valor(linha_df, 'Ingresso de $'))
        val_movimentado = converter_moeda(obter_valor(linha_df, 'Total em Movimentacoes Financeiras'))
        saldo_conta = converter_moeda(obter_valor(linha_df, 'Saldo em conta'))
        dev_uniao = converter_moeda(obter_valor(linha_df, 'Devolucao de Saldo p Uniao'))
        vl_devolvido = converter_moeda(obter_valor(linha_df, 'Vl Devolvido'))

        perc_fisica = converter_percentual(obter_valor(linha_df, 'Execução Física')) * 100
        perc_analise = converter_percentual(obter_valor(linha_df, 'Percentual de Evolucao da Analise PC')) * 100

        dt_ini = converter_data(obter_valor(linha_df, 'Inicio Vigencia'))
        dt_fim = converter_data(obter_valor(linha_df, 'Fim Vigencia'))
        dt_env = converter_data(obter_valor(linha_df, 'Data de Envio da PC'))
        hoje = datetime.now()

               # SEMÁFORO 1: CONCILIAÇÃO FINANCEIRA & DEVOLUÇÃO PARA UNIÃO
        if em_exec:
            s1_cor, s1_bg, s1_icone = "#004085", "#cce5ff", "🔵"
            s1_titulo = "EM EXECUÇÃO FINANCEIRA"
            s1_detalhe = f"Saldo em conta: {fmt_brl(saldo_conta)}"
        else:
            inconformidade = (val_liberado + val_ingresso - val_movimentado - dev_uniao) - vl_devolvido
            if inconformidade > 0.01:
                s1_cor, s1_bg, s1_icone = "#721c24", "#f8d7da", "🔴"
                s1_titulo = "INCONFORMIDADE FINANCEIRA"
                s1_detalhe = f"Não devolveu {fmt_brl(inconformidade)}"
            elif dev_uniao > 0.01:
                s1_cor, s1_bg, s1_icone = "#155724", "#d4edda", "🟢"
                s1_titulo = "DEVOLUÇÃO PARA UNIÃO"
                s1_detalhe = f"Devolvido: {fmt_brl(dev_uniao)}"
            else:
                s1_cor, s1_bg, s1_icone = "#155724", "#d4edda", "🟢"
                s1_titulo = "CONCILIAÇÃO REGULAR"
                s1_detalhe = "Sem pendência de devolução"



        # SEMÁFORO 2: VIGÊNCIA & EXECUÇÃO
        if dt_fim and dt_fim < hoje:
            if perc_fisica >= 99.9:
                s2_cor, s2_bg, s2_icone = "#155724", "#d4edda", "🟢"
                s2_titulo = "EXECUÇÃO FÍSICA 100%"
                s2_detalhe = "Vigência encerrada / Concluído"
            else:
                s2_cor, s2_bg, s2_icone = "#856404", "#fff3cd", "🟡"
                s2_titulo = "VIGÊNCIA ESGOTADA"
                s2_detalhe = f"Execução Física em {perc_fisica:.1f}%"
        elif dt_ini and dt_fim and dt_fim > dt_ini:
            dias_rest = (dt_fim - hoje).days
            perc_tempo = ((hoje - dt_ini).days / (dt_fim - dt_ini).days) * 100
            if (perc_tempo - perc_fisica) > 25:
                s2_cor, s2_bg, s2_icone = "#721c24", "#f8d7da", "🔴"
                s2_titulo = "SITUAÇÃO CRÍTICA / RITMO"
                s2_detalhe = f"Físico {perc_fisica:.0f}% vs Prazo {perc_tempo:.0f}%"
            else:
                s2_cor, s2_bg, s2_icone = "#155724", "#d4edda", "🟢"
                s2_titulo = "EXECUÇÃO ADEQUADA"
                s2_detalhe = f"Restam {dias_rest} dias de vigência"
        else:
            s2_cor, s2_bg, s2_icone = "#004085", "#cce5ff", "🔵"
            s2_titulo = status_exec.upper()[:24] if status_exec else "EM MONITORAMENTO"
            s2_detalhe = f"Execução Física: {perc_fisica:.1f}%"

        # SEMÁFORO 3: PRESTAÇÃO DE CONTAS & ANÁLISE
        atraso_envio = converter_moeda(obter_valor(linha_df, 'Dias de Atraso Envio da PC'))
        dias_apos_envio = converter_moeda(obter_valor(linha_df, 'Dias apos Envio da PC'))

        if perc_analise >= 99.9:
            s3_cor, s3_bg, s3_icone = "#155724", "#d4edda", "🟢"
            s3_titulo = "ANÁLISE PC CONCLUÍDA"
            s3_detalhe = "100% analisada"
        elif dt_env and dt_fim and dt_env < dt_fim:
            s3_cor, s3_bg, s3_icone = "#155724", "#d4edda", "🟢"
            s3_titulo = "ENVIO PC ANTECIPADO"
            s3_detalhe = f"Análise em {perc_analise:.0f}% ({int(dias_apos_envio)}d)"
        elif atraso_envio > 0 and not dt_env:
            s3_cor, s3_bg, s3_icone = "#721c24", "#f8d7da", "🔴"
            s3_titulo = "ATRASO NO ENVIO DA PC"
            s3_detalhe = f"{int(atraso_envio)} dias em atraso"
        elif dias_apos_envio > 90 and perc_analise < 50:
            s3_cor, s3_bg, s3_icone = "#721c24", "#f8d7da", "🔴"
            s3_titulo = "ATRASO NA ANÁLISE"
            s3_detalhe = f"{int(dias_apos_envio)} dias ({perc_analise:.0f}% concl.)"
        else:
            s3_cor, s3_bg, s3_icone = "#856404", "#fff3cd", "🟡"
            s3_titulo = "PC EM DESENVOLVIMENTO"
            s3_detalhe = f"Evolução Análise: {perc_analise:.0f}%"

        # SEMÁFORO 4: RESTO A PAGAR & SALDO EM CONTA
        if abs(saldo_conta) <= 0.01:
            s4_cor, s4_bg, s4_icone = "#155724", "#d4edda", "🟢"
            s4_titulo = "RAP CANCELADO / ZERADO"
            s4_detalhe = "Saldo em conta: R$ 0,00"
        elif not em_exec and abs(saldo_conta) > 0.01:
            s4_cor, s4_bg, s4_icone = "#721c24", "#f8d7da", "🔴"
            s4_titulo = "SALDO RESIDUAL EM CONTA"
            s4_detalhe = f"Saldo: {fmt_brl(saldo_conta)}"
        else:
            s4_cor, s4_bg, s4_icone = "#856404", "#fff3cd", "🟡"
            s4_titulo = "SALDO / RP EM EXECUÇÃO"
            s4_detalhe = f"Saldo: {fmt_brl(saldo_conta)}"

        c1, c2, c3, c4 = st.columns(4)
        cards = [
            (c1, s1_cor, s1_bg, s1_icone, s1_titulo, s1_detalhe),
            (c2, s2_cor, s2_bg, s2_icone, s2_titulo, s2_detalhe),
            (c3, s3_cor, s3_bg, s3_icone, s3_titulo, s3_detalhe),
            (c4, s4_cor, s4_bg, s4_icone, s4_titulo, s4_detalhe),
        ]
        for col, cor, bg, icone, titulo, detalhe in cards:
            with col:
                st.markdown(
                    f"""
                    <div style="background-color: {bg}; border-left: 6px solid {cor}; border-radius: 6px; padding: 10px 12px; margin-bottom: 10px; min-height: 82px;">
                        <div style="color: {cor}; font-weight: 800; font-size: 12px; letter-spacing: 0.3px;">{icone} {titulo}</div>
                        <div style="color: #212529; font-size: 12px; margin-top: 4px; font-weight: 500;">{detalhe}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
                       # --- LINHA INFERIOR DE DIAGNÓSTICO (4 CARTÕES ALINHADOS COM A LINHA SUPERIOR) ---
        perc_evol_exec = converter_percentual(obter_valor(linha_df, 'Percental Evolucao da Execucao')) * 100

        # SEMÁFORO 5: COMPATIBILIDADE DOCUMENTAL VS. EXECUÇÃO FINANCEIRA
        if val_liberado <= 0.0:
            s5_cor, s5_bg, s5_icone = "#495057", "#e9ecef", "⚪"
            s5_titulo = "DESEMBOLSO ZERO"
            s5_detalhe = "Verificar proc. de execução"
        else:
            perc_mov_desemb = (val_movimentado / val_liberado) * 100
            dif_doc_fin = perc_evol_exec - perc_mov_desemb

            if dif_doc_fin <= -30:
                s5_cor, s5_bg, s5_icone = "#721c24", "#f8d7da", "🔴"
                s5_titulo = "SEM DOCS. COMPROBATÓRIOS"
            elif dif_doc_fin <= -10:
                s5_cor, s5_bg, s5_icone = "#856404", "#ffe5d0", "🟠"
                s5_titulo = "DOCS. INSUFICIENTES"
            elif dif_doc_fin <= 10:
                s5_cor, s5_bg, s5_icone = "#155724", "#d4edda", "🟢"
                s5_titulo = "DOCS. COMPATÍVEIS"
            else:
                s5_cor, s5_bg, s5_icone = "#004085", "#cce5ff", "🔵"
                s5_titulo = "DOCS. SUPERIORES AO FIN."

            s5_detalhe = f"Docs: {perc_evol_exec:.0f}% vs Fin: {perc_mov_desemb:.0f}% ({dif_doc_fin:+.0f} p.p.)"

        # SEMÁFORO 6: APROVEITAMENTO DO CRÉDITO ORÇAMENTÁRIO (DESEMBOLSO / EMPENHADO)
        if val_empenhado <= 0.0:
            s6_cor, s6_bg, s6_icone = "#155724", "#d4edda", "✅"
            s6_titulo = "ORÇAMENTO EXECUTADO"
            s6_detalhe = "Empenhado zerado (R$ 0,00)"
        elif val_liberado <= 0.0:
            s6_cor, s6_bg, s6_icone = "#495057", "#e9ecef", "⚪"
            s6_titulo = "SEM APROVEIT. ORÇAMENTO"
            s6_detalhe = f"Empenhado: {fmt_brl(val_empenhado)}"
        else:
            ratio_orc = val_liberado / val_empenhado
            if ratio_orc >= 0.90:
                s6_cor, s6_bg, s6_icone = "#155724", "#d4edda", "🟢"
                s6_titulo = "APROVEIT. ELEVADO"
            elif ratio_orc >= 0.75:
                s6_cor, s6_bg, s6_icone = "#856404", "#fff3cd", "🟡"
                s6_titulo = "APROVEIT. RELEVANTE"
            elif ratio_orc >= 0.50:
                s6_cor, s6_bg, s6_icone = "#856404", "#ffe5d0", "🟠"
                s6_titulo = "APROVEIT. BAIXO"
            else:
                s6_cor, s6_bg, s6_icone = "#721c24", "#f8d7da", "🔴"
                s6_titulo = "APROVEIT. MUITO BAIXO"

            s6_detalhe = f"Liberado/Emp.: {ratio_orc*100:.1f}%"

        # SEMÁFORO 7: ESTÁGIO DA EXECUÇÃO FINANCEIRA (MOVIMENTADO / DESEMBOLSO)
        if val_liberado <= 0.0:
            s7_cor, s7_bg, s7_icone = "#495057", "#e9ecef", "⚪"
            s7_titulo = "SEM DESEMBOLSO"
            s7_detalhe = "Aguardando liberação"
        elif val_movimentado <= 0.0:
            s7_cor, s7_bg, s7_icone = "#721c24", "#f8d7da", "🔴"
            s7_titulo = "EXEC. NÃO INICIADA"
            s7_detalhe = "0,0% movimentado"
        else:
            ratio_mov = val_movimentado / val_liberado
            if ratio_mov <= 0.25:
                s7_cor, s7_bg, s7_icone = "#856404", "#ffe5d0", "🟠"
                s7_titulo = "EXEC. INCIPIENTE"
            elif ratio_mov <= 0.50:
                s7_cor, s7_bg, s7_icone = "#856404", "#fff3cd", "🟡"
                s7_titulo = "EXEC. PARCIAL"
            elif ratio_mov <= 0.90:
                s7_cor, s7_bg, s7_icone = "#155724", "#d4edda", "🟢"
                s7_titulo = "EXEC. SUBSTANCIAL"
            elif ratio_mov < 1.00:
                s7_cor, s7_bg, s7_icone = "#004085", "#cce5ff", "🔵"
                s7_titulo = "EXEC. AVANÇADA"
            else:
                s7_cor, s7_bg, s7_icone = "#155724", "#d4edda", "✅"
                s7_titulo = "EXEC. INTEGRAL"

            s7_detalhe = f"Movim./Desemb.: {ratio_mov*100:.1f}%"

        # SEMÁFORO 8: VIABILIDADE TEMPORAL (I3 = % EXECUÇÃO + L8 = % TEMPO RESTANTE)
        if dt_ini and dt_fim and dt_fim > dt_ini:
            dias_rest_l8 = max(0, (dt_fim - hoje).days)
            perc_tempo_rest_l8 = (dias_rest_l8 / (dt_fim - dt_ini).days) * 100
        else:
            perc_tempo_rest_l8 = 0.0

        indice_viabilidade = perc_evol_exec + perc_tempo_rest_l8

        if perc_tempo_rest_l8 <= 0.0:
            if perc_evol_exec >= 99.9:
                s8_cor, s8_bg, s8_icone = "#155724", "#d4edda", "✅"
                s8_titulo = "CONCLUÍDO NO PRAZO"
                s8_detalhe = "Execução 100% / Vigência encerrada"
            else:
                s8_cor, s8_bg, s8_icone = "#721c24", "#f8d7da", "💀"
                s8_titulo = "CRÍTICA / INEXEQUÍVEL"
                s8_detalhe = f"Vigência esgotada ({perc_evol_exec:.0f}% exec.)"
        elif indice_viabilidade < 100.0:
            s8_cor, s8_bg, s8_icone = "#721c24", "#f8d7da", "🤕"
            s8_titulo = "EXECUÇÃO RECUPERÁVEL"
            s8_detalhe = f"Vigência ({perc_tempo_rest_l8:.0f}%) < Pendente ({100-perc_evol_exec:.0f}%)"
        elif indice_viabilidade < 120.0:
            s8_cor, s8_bg, s8_icone = "#856404", "#ffe5d0", "🤒"
            s8_titulo = "EXECUÇÃO EM ATENÇÃO"
            s8_detalhe = f"Prazo apenas suficiente ({indice_viabilidade:.0f}%)"
        elif indice_viabilidade < 150.0:
            s8_cor, s8_bg, s8_icone = "#856404", "#fff3cd", "😐"
            s8_titulo = "EXECUÇÃO TEMPESTIVA"
            s8_detalhe = f"Prazo compatível ({indice_viabilidade:.0f}%)"
        else:
            s8_cor, s8_bg, s8_icone = "#155724", "#d4edda", "🙂"
            s8_titulo = "FOLGA TEMPORAL"
            s8_detalhe = f"Suficiente p/ conclusão ({indice_viabilidade:.0f}%)"

        c5, c6, c7, c8 = st.columns(4)
        cards_inf = [
            (c5, s5_cor, s5_bg, s5_icone, s5_titulo, s5_detalhe),
            (c6, s6_cor, s6_bg, s6_icone, s6_titulo, s6_detalhe),
            (c7, s7_cor, s7_bg, s7_icone, s7_titulo, s7_detalhe),
            (c8, s8_cor, s8_bg, s8_icone, s8_titulo, s8_detalhe),
        ]
        for col_inf, cor, bg, icone, titulo, detalhe in cards_inf:
            with col_inf:
                st.markdown(
                    f"""
                    <div style="background-color: {bg}; border-left: 6px solid {cor}; border-radius: 6px; padding: 10px 12px; margin-bottom: 12px; min-height: 82px;">
                        <div style="color: {cor}; font-weight: 800; font-size: 12px; letter-spacing: 0.3px;">{icone} {titulo}</div>
                        <div style="color: #212529; font-size: 12px; margin-top: 4px; font-weight: 500;">{detalhe}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
    st.title("🔍 Consulta de Convênios (Conrepass)")

    col_sel, _ = st.columns(2)
    with col_sel:
        instrumentos = sorted(df["Instrumento"].dropna().unique())
        instrumento = st.selectbox("Selecione o número do convênio:", instrumentos)

    if instrumento:
        resultado = df[df["Instrumento"].astype(str).str.strip() == str(instrumento).strip()]

        if not resultado.empty:
            st.sidebar.header("Menu de Controle")
            menu_blocos = st.sidebar.radio(
                "Selecione o Bloco de Informações",
                [
                    "🔑 Identificação",
                    "📅 Vigência / Datas",
                    "📊 Execução Financeira",
                    "📑 Prestação de Contas",
                    "📝 Monitoramento",
                    "⚠️ Alertas",
                    "📈 Painel Gerencial"
                ]
            )

            st.sidebar.markdown("---")
            st.sidebar.subheader("Ações do Repass")

            csv_data = df.to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig")
            st.sidebar.download_button(
                label="📥 Baixar Base Completa",
                data=csv_data,
                file_name="convenios_atualizado.csv",
                mime="text/csv",
                use_container_width=True
            )

            st.markdown("---")
            if "Painel Gerencial" not in menu_blocos:
                st.subheader(f"📌 {menu_blocos} — Convênio nº {instrumento}")
                renderizar_semaforos_diagnostico(resultado)
            else:
                st.subheader(f"📌 {menu_blocos}")

            if "🔑 Identificação" in menu_blocos:
                col_a, col_b = st.columns(2)
                with col_a:
                    st.write(f"**Instrumento:** {obter_valor(resultado, 'Instrumento')}")
                    st.write(f"**Ano:** {obter_valor(resultado, 'Ano')}")
                    st.write(f"**Modalidade:** {obter_valor(resultado, 'Modalidade')}")
                    st.write(f"**Processo SEI:** {obter_valor(resultado, 'Processo SEI')}")
                with col_b:
                    st.write(f"**Nome Proponente:** {obter_valor(resultado, 'Nome Proponente')}")
                    st.write(f"**CNPJ:** {obter_valor(resultado, 'CNPJ')}")
                    st.write(f"**Situação:** {obter_valor(resultado, 'Situacao')}")
                st.info(f"**Objeto:** {obter_valor(resultado, 'Objeto')}")
# --- FIM DA PARTE 2 ---
            elif "📅 Vigência / Datas" in menu_blocos:
                inicio_str = obter_valor(resultado, 'Inicio Vigencia')
                fim_str = obter_valor(resultado, 'Fim Vigencia')
                limite_pc_str = obter_valor(resultado, 'Data Limite para Apresentar PC')
                envio_pc_str = obter_valor(resultado, 'Data de Envio da PC')

                col_v1, col_v2 = st.columns(2)
                with col_v1:
                    st.write(f"**Início Vigência:** {inicio_str}")
                    st.write(f"**Fim Vigência:** {fim_str}")
                with col_v2:
                    st.write(f"**Data Limite para Apresentar PC:** {limite_pc_str}")
                    st.write(f"**Prestação de Contas Apresentada em:** {envio_pc_str}")

                dt_ini = converter_data(inicio_str)
                dt_fim = converter_data(fim_str)
                dt_lim = converter_data(limite_pc_str)
                dt_env = converter_data(envio_pc_str)
                hoje = datetime.now()

                st.markdown("---")
                if dt_ini and dt_fim and dt_fim > dt_ini:
                    total_dias_vig = (dt_fim - dt_ini).days
                    dias_restantes_vig = (dt_fim - hoje).days

                    if dias_restantes_vig <= 0:
                        st.write("**Status da Vigência:** Prazo esgotado (0% restante)")
                        barra_progresso_colorida(100, "#dc3545", "VIGÊNCIA ESGOTADA")
                    else:
                        perc_restante = max(0.0, min(100.0, (dias_restantes_vig / total_dias_vig) * 100))
                        cor_barra = "#28a745" if perc_restante > 25 else "#007bff"
                        st.write(f"**Prazo Restante da Vigência:** {perc_restante:.1f}% ({dias_restantes_vig} dias restantes)")
                        barra_progresso_colorida(perc_restante, cor_barra, f"{perc_restante:.1f}% restante")

                    if dt_env:
                        if dt_env < dt_fim:
                            st.success(f"✅ **Apresentação Antecipada:** A PC foi enviada {(dt_fim - dt_env).days} dias antes do término da vigência!")
                        else:
                            st.info(f"📩 **PC Enviada:** Apresentada em {envio_pc_str}.")
                    elif dias_restantes_vig > 0:
                        st.info(f"⏳ **Em Vigência:** Restam **{dias_restantes_vig} dias** para o término da execução.")
                    else:
                        st.warning("⚠️ **Vigência Encerrada:** Convênio em fase de Prestação de Contas (prazo de 60 dias).")
                        if dt_lim and dt_lim > dt_fim:
                            total_prazo_pc = (dt_lim - dt_fim).days
                            dias_restantes_pc = (dt_lim - hoje).days

                            if dias_restantes_pc <= 0:
                                st.write("**Prazo para Entrega da PC (60 dias):** Esgotado")
                                barra_progresso_colorida(100, "#dc3545", "PRAZO DE PC EXPIRADO")
                                st.error(f"🚨 **Prazo Expirado:** Atraso de **{abs(dias_restantes_pc)} dias** na entrega da PC!")
                            else:
                                perc_pc_restante = max(0.0, min(100.0, (dias_restantes_pc / total_prazo_pc) * 100))
                                cor_pc = "#28a745" if perc_pc_restante > 25 else "#007bff"
                                st.write(f"**Prazo Restante para Entrega da PC:** {perc_pc_restante:.1f}% ({dias_restantes_pc} dias restantes)")
                                barra_progresso_colorida(perc_pc_restante, cor_pc, f"{perc_pc_restante:.1f}% restante")
                                st.warning(f"⏰ Restam **{dias_restantes_pc} dias** para a data limite de entrega da PC ({limite_pc_str}).")
# --- FIM DO BLOCO 1 ---       
            elif "📊 Execução Financeira" in menu_blocos:
                val_global_str = obter_valor(resultado, 'Valor Global')
                val_empenhado_str = obter_valor(resultado, 'Valor Empenhado')
                val_liberado_str = obter_valor(resultado, 'Valor Liberado')
                val_contra_str = obter_valor(resultado, 'Valor de Contrapartida')
                ingresso_str = obter_valor(resultado, 'Ingresso de $')
                movimentacoes_str = obter_valor(resultado, 'Total em Movimentacoes Financeiras')
                saldo_str = obter_valor(resultado, 'Saldo em conta')
                devolvido_str = obter_valor(resultado, 'Vl Devolvido')
                exec_fin_cc_str = obter_valor(resultado, 'Execucao Financeira Concedente e Convenente')
                dev_uniao_str = obter_valor(resultado, 'Devolucao de Saldo p Uniao')
                resto_pagar_str = obter_valor(resultado, 'Resto a Pagar')

                col_c, col_d = st.columns(2)
                with col_c:
                    st.write(f"**Valor Global:** R$ {val_global_str}")
                    st.write(f"**Valor Empenhado:** R$ {val_empenhado_str}")
                    st.write(f"**Valor Liberado:** R$ {val_liberado_str}")
                    st.write(f"**Valor de Contrapartida:** R$ {val_contra_str}")
                    st.write(f"**Ingresso de R$ (Rendimentos/Contrapartida):** R$ {ingresso_str}")
                with col_d:
                    st.write(f"**Total em Movimentações:** R$ {movimentacoes_str}")
                    st.write(f"**Saldo em Conta:** R$ {saldo_str}")
                    st.write(f"**Vl Devolvido:** R$ {devolvido_str}")
                    st.write(f"**Execução Financeira Conc./Conv.:** {exec_fin_cc_str}")
                    st.write(f"**Devolução de Saldo p/ União:** R$ {dev_uniao_str}")
                st.warning(f"**Resto a Pagar:** R$ {resto_pagar_str}")

                # --- INDICADORES COMPARATIVOS FÍSICO-FINANCEIROS E DE VIGÊNCIA ---
                st.markdown("---")
                st.markdown("#### 📈 Indicadores Físico-Financeiros & Risco de Prazo")

                val_liberado = converter_moeda(val_liberado_str)
                val_ingresso = converter_moeda(ingresso_str)
                val_movimentado = converter_moeda(movimentacoes_str)

                exec_fisica_str = obter_valor(resultado, 'Execução Física')
                perc_fisica_100 = converter_percentual(exec_fisica_str) * 100

                # Cálculo atualizado: Total Movimentado / (Valor Liberado + Ingresso de Contrapartida)
                base_financeira = val_liberado + val_ingresso
                if base_financeira > 0:
                    perc_exec_financeira = (val_movimentado / base_financeira) * 100
                else:
                    perc_exec_financeira = 0.0

                col_ind1, col_ind2 = st.columns(2)
                with col_ind1:
                    st.write(f"**Execução Financeira Geral:** {perc_exec_financeira:.2f}%")
                    cor_fin = "#28a745" if perc_exec_financeira >= 100 else ("#007bff" if perc_exec_financeira >= 50 else "#ffc107")
                    barra_progresso_colorida(min(100.0, perc_exec_financeira), cor_fin, f"{perc_exec_financeira:.2f}% executado")

                with col_ind2:
                    st.write(f"**Execução Física do Objeto:** {perc_fisica_100:.2f}%")
                    cor_fis = "#28a745" if perc_fisica_100 >= 100 else ("#007bff" if perc_fisica_100 >= 50 else "#ffc107")
                    barra_progresso_colorida(perc_fisica_100, cor_fis, f"{perc_fisica_100:.2f}% físico")

                # Verificação de prazo restante da vigência
                dt_ini = converter_data(obter_valor(resultado, 'Inicio Vigencia'))
                dt_fim = converter_data(obter_valor(resultado, 'Fim Vigencia'))
                hoje = datetime.now()

                if dt_ini and dt_fim and dt_fim > dt_ini:
                    total_dias_vig = (dt_fim - dt_ini).days
                    dias_restantes = (dt_fim - hoje).days
                    perc_tempo_restante = max(0.0, (dias_restantes / total_dias_vig) * 100)

                    # Crítica 1: Execução financeira < 100% E física < 100% com prazo crítico ou encerrado
                    if perc_exec_financeira < 100.0 and perc_fisica_100 < 100.0:
                        if dias_restantes <= 0:
                            st.error(
                                f"🚨 **CRÍTICA DE ENCERRAMENTO:** Vigência **esgotada** com execução financeira em "
                                f"**{perc_exec_financeira:.2f}%** e execução física em **{perc_fisica_100:.2f}%**. "
                                f"Risco imediato de devolução de saldo ou inexecução parcial!"
                            )
                        elif dias_restantes <= 60 or perc_tempo_restante <= 20.0:
                            st.warning(
                                f"⚠️ **ALERTA CRÍTICO DE PRAZO:** Restam apenas **{dias_restantes} dias** ({perc_tempo_restante:.1f}% da vigência), "
                                f"mas a execução financeira está em **{perc_exec_financeira:.2f}%** e a física em **{perc_fisica_100:.2f}%**."
                            )

                    # Crítica 2: Descompasso físico-financeiro
                    if perc_exec_financeira - perc_fisica_100 > 20.0:
                        st.info(
                            f"🔎 **Nota Técnica (Descompasso):** A execução financeira ({perc_exec_financeira:.2f}%) está "
                            f"**{perc_exec_financeira - perc_fisica_100:.2f} pontos percentuais** acima da execução física ({perc_fisica_100:.2f}%)."
                        )
            elif "📑 Prestação de Contas" in menu_blocos:
                col_e, col_f = st.columns(2)
                with col_e:
                    st.write(f"**Dias de Atraso Envio da PC:** {obter_valor(resultado, 'Dias de Atraso Envio da PC')}")
                    st.write(f"**PC Informatizada:** {obter_valor(resultado, 'PC Informatizada')}")
                    st.write(f"**Nota de Risco:** {obter_valor(resultado, 'Nota de Risco')}")
                    st.write(f"**Limite Toler Risco:** {obter_valor(resultado, 'Limite Toler Risco')}")
                    st.write(f"**Faixa de Risco:** {obter_valor(resultado, 'Faixa de Risco')}")
                    st.write(f"**Grau de Prioridade:** {obter_valor(resultado, 'Grau de Prioridade')}")
                with col_f:
                    st.write(f"**Relatórios de Execução:** {obter_valor(resultado, 'Relatorios de Execucao')}")
                    st.write(f"**Parecer Financeiro:** {obter_valor(resultado, 'Parecer Financeiro')}")
                    st.write(f"**Parecer Tec-Mérito:** {obter_valor(resultado, 'Parecer Tec -Merito')}")
                    st.write(f"**Análise de Equipamentos:** {obter_valor(resultado, 'Analise de Equipamentos')}")
                    st.write(f"**Ação de Análise de PC:** {obter_valor(resultado, 'Acao de Analise de PC')}")
                    st.write(f"**Pareceres Incluídos na Plataforma:** {obter_valor(resultado, 'Pareceres Incluidos na Plataforma')}")

                    analise_pc_str = obter_valor(resultado, 'Percentual de Evolucao da Analise PC')
                    dias_apos_envio_str = obter_valor(resultado, 'Dias apos Envio da PC')
                    perc_analise = converter_percentual(analise_pc_str)

                    st.write(f"**Percentual de Evolução da Análise PC:** {analise_pc_str}")
                    st.progress(perc_analise)

                    try:
                        dias_espera = float(str(dias_apos_envio_str).replace(",", "."))
                        if dias_espera > 90 and perc_analise < 0.50:
                            st.error(f"🐢 **Alerta de Eficiência:** PC enviada há **{int(dias_espera)} dias** com apenas **{perc_analise*100:.0f}%** da análise concluída.")
                        elif dias_espera > 0:
                            st.info(f"⏱️ Tempo decorrido desde o envio da PC: **{int(dias_espera)} dias**.")
                    except Exception:
                        pass

                # --- RESUMO FINANCEIRO DE ENCERRAMENTO (APÓS ALERTA DE EFICIÊNCIA) ---
                st.markdown("---")
                saldo_str = obter_valor(resultado, 'Saldo em conta')
                devolvido_str = obter_valor(resultado, 'Vl Devolvido')
                exec_fin_cc_str = obter_valor(resultado, 'Execucao Financeira Concedente e Convenente')
                dev_uniao_str = obter_valor(resultado, 'Devolucao de Saldo p Uniao')
                resto_pagar_str = obter_valor(resultado, 'Resto a Pagar')

                # Regra do Resto a Pagar: se saldo = 0, então CANCELADO
                saldo_num = converter_moeda(saldo_str)
                if saldo_num == 0.0:
                    resto_pagar_exibicao = "CANCELADO"
                else:
                    resto_pagar_exibicao = f"R$ {resto_pagar_str}" if resto_pagar_str != "Não informado" else resto_pagar_str

                col_fin_pc1, col_fin_pc2 = st.columns(2)
                with col_fin_pc1:
                    st.write(f"**Saldo em Conta:** R$ {saldo_str}")
                    st.write(f"**Vl Devolvido:** R$ {devolvido_str}")
                    st.write(f"**Execução Financeira Conc./Conv.:** {exec_fin_cc_str}")
                with col_fin_pc2:
                    st.write(f"**Devolução de Saldo p/ União:** {dev_uniao_str}")
                    if resto_pagar_exibicao == "CANCELADO":
                        st.error(f"**Resto a Pagar:** {resto_pagar_exibicao}")
                    else:
                        st.warning(f"**Resto a Pagar:** {resto_pagar_exibicao}")


            elif "📝 Monitoramento" in menu_blocos:
                situacao_exec = str(obter_valor(resultado, 'Status de Execucao'))
                situacao_geral = str(obter_valor(resultado, 'Situacao'))
                acao_monit_exec = obter_valor(resultado, 'Acao de Monitoramnto Execucao')
                evol_exec_str = obter_valor(resultado, 'Percental Evolucao da Execucao')
                exec_fisica_str = obter_valor(resultado, 'Execução Física')
                analise_pc_str = obter_valor(resultado, 'Percentual de Evolucao da Analise PC')

                perc_exec = converter_percentual(evol_exec_str)
                perc_fisica = converter_percentual(exec_fisica_str)
                perc_analise = converter_percentual(analise_pc_str)

                col_g, col_h = st.columns(2)
                with col_g:
                    st.write(f"**Situação Geral:** {situacao_geral}")
                    st.write(f"**Status de Execução:** {situacao_exec}")
                    st.write(f"**Ação de Monitoramento:** {acao_monit_exec}")
                with col_h:
                    st.write(f"**Técnico / Analista:** {obter_valor(resultado, 'Tecnico / Analista')}")
                    st.write(f"**Data de Vínculo Fiscal:** {obter_valor(resultado, 'Data de Vinculo Fiscal')}")

                st.markdown("---")
                col_p1, col_p2, col_p3 = st.columns(3)
                with col_p1:
                    st.write(f"**Evolução da Execução:** {evol_exec_str}")
                    st.progress(perc_exec)
                with col_p2:
                    st.write(f"**Execução Física:** {exec_fisica_str}")
                    st.progress(perc_fisica)
                with col_p3:
                    st.write(f"**Evolução Análise PC:** {analise_pc_str}")
                    st.progress(perc_analise)

                st.markdown("---")
                st.markdown("#### 🚨 Central de Críticas e Alertas de Monitoramento")

                # Verifica se o convênio está "Em Execução" (checa tanto Status de Execucao quanto Situacao)
                em_execucao = ("em execu" in normalizar_texto(situacao_exec)) or ("em execu" in normalizar_texto(situacao_geral))

                # 1. Comparativo de Ritmo (apenas se estiver Em Execução)
                if em_execucao:
                    dt_ini = converter_data(obter_valor(resultado, 'Inicio Vigencia'))
                    dt_fim = converter_data(obter_valor(resultado, 'Fim Vigencia'))
                    if dt_ini and dt_fim and dt_fim > dt_ini:
                        perc_tempo = max(0.0, min(1.0, (datetime.now() - dt_ini).days / (dt_fim - dt_ini).days))
                        if perc_tempo - perc_exec > 0.25:
                            st.warning(f"⚠️ **Atenção ao Ritmo:** Já decorreram **{perc_tempo*100:.0f}%** da vigência, mas a execução está em **{perc_exec*100:.0f}%**.")
                        else:
                            st.success(f"✅ **Ritmo Adequado:** Execução ({perc_exec*100:.0f}%) compatível com o tempo decorrido ({perc_tempo*100:.0f}%).")

                # Coleta e conversão de valores financeiros para as regras de auditoria
                val_empenhado = converter_moeda(obter_valor(resultado, 'Valor Empenhado'))
                val_liberado = converter_moeda(obter_valor(resultado, 'Valor Liberado'))
                val_ingresso = converter_moeda(obter_valor(resultado, 'Ingresso de $'))
                val_movimentado = converter_moeda(obter_valor(resultado, 'Total em Movimentacoes Financeiras'))
                saldo_conta = converter_moeda(obter_valor(resultado, 'Saldo em conta'))
                dev_uniao = converter_moeda(obter_valor(resultado, 'Devolucao de Saldo p Uniao'))
                vl_devolvido_total = converter_moeda(obter_valor(resultado, 'Vl Devolvido'))
                resto_pagar = converter_moeda(obter_valor(resultado, 'Resto a Pagar'))

                # Formata número para moeda brasileira (R$ 1.234,56)
                def fmt_brl(v):
                    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

                # 2. Alertas exclusivos para convênios DIFERENTES de "Em Execução"
                if not em_execucao:
                    # 2A. Saldo em Empenho / Resto a Pagar
                    saldo_empenho = resto_pagar if resto_pagar > 0 else max(0.0, val_empenhado - val_liberado)
                    if saldo_empenho > 0.01:
                        st.error(f"🚨 **Alerta de Saldo em Empenho:** Convênio não está em execução, mas possui saldo em empenho/RP de **{fmt_brl(saldo_empenho)}**.")

                    # 2B. Alerta de Saldo em Conta diferente de zero (positivo ou negativo)
                    if abs(saldo_conta) > 0.01:
                        if saldo_conta > 0:
                            st.error(f"💰 **Alerta de Saldo em Conta (Diferente de Zero):** Convênio não está em execução e apresenta saldo positivo de **{fmt_brl(saldo_conta)}** pendente de devolução/regularização.")
                        else:
                            st.error(f"🚨 **Alerta de Saldo Negativo em Conta:** Convênio não está em execução e registra saldo negativo de **{fmt_brl(saldo_conta)}**.")

                    # 2C. Cálculo de Inconformidade no Saldo:
                    # (Desembolso + Ingresso de Contrapartida + Rendimentos - Valor Movimentado - Devolvido a União) - (Devolvido União + Devolvido Convenente) > 0
                    termo_1 = val_liberado + val_ingresso - val_movimentado - dev_uniao
                    termo_2 = vl_devolvido_total
                    inconformidade = termo_1 - termo_2

                    if inconformidade > 0.01:
                        st.error(
                            f"🛑 **Inconformidade de {fmt_brl(inconformidade)}:** Diferença apurada na conciliação entre "
                            f"recursos ingressados/movimentados e valores devolvidos em convênio não vigente/fora de execução."
                        )

                # 3. Alertas da Planilha (Consolidados no Monitoramento)
                alerta_fin = str(obter_valor(resultado, 'ALERTA de Execucao Financeira', padrao="")).strip()
                alerta_desemb = str(obter_valor(resultado, 'ALERTA Sem Desembolso', padrao="")).strip()
                alerta_150 = str(obter_valor(resultado, 'ALERTA Sem Pgt + 150 Dias', padrao="")).strip()
                acordao_tcu = str(obter_valor(resultado, 'Acordao TCU1203', padrao="")).strip()

                if alerta_fin and alerta_fin not in ["-", "0", "Não informado"]:
                    st.error(f"⚠️ **ALERTA de Execução Financeira:** {alerta_fin}")
                if alerta_desemb and alerta_desemb not in ["-", "0", "Não informado"]:
                    st.error(f"⚠️ **ALERTA Sem Desembolso:** {alerta_desemb}")
                if alerta_150 and alerta_150 not in ["-", "0", "Não informado"]:
                    st.error(f"⚠️ **ALERTA Sem Pgt + 150 Dias:** {alerta_150}")
                if acordao_tcu and acordao_tcu not in ["-", "0", "Não informado"]:
                    st.info(f"⚖️ **Acórdão TCU 1203:** {acordao_tcu}")
            elif "⚠️ Alertas" in menu_blocos:
                st.markdown(f"#### 🎯 Alertas e Observações do Convênio (`{instrumento}`)")

                col_al1, col_al2 = st.columns(2)
                with col_al1:
                    st.error(f"⚠️ **ALERTA de Execução Financeira:** {obter_valor(resultado, 'ALERTA de Execucao Financeira')}")
                    st.error(f"⚠️ **ALERTA Sem Desembolso:** {obter_valor(resultado, 'ALERTA Sem Desembolso')}")
                    st.error(f"⚠️ **ALERTA Sem Pgt + 150 Dias:** {obter_valor(resultado, 'ALERTA Sem Pgt + 150 Dias')}")
                with col_al2:
                    st.write(f"**Acórdão TCU1203:** {obter_valor(resultado, 'Acordao TCU1203')}")
                    st.write(f"**Grau de Prioridade:** {obter_valor(resultado, 'Grau de Prioridade')}")

                    saldo_atual = converter_moeda(obter_valor(resultado, 'Saldo em conta'))
                    if abs(saldo_atual) > 0.01:
                        st.warning(f"💰 **Saldo em Conta Diferente de Zero:** R$ {obter_valor(resultado, 'Saldo em conta')}")

                # --- CONTEÚDO MIGRADO: ANOTAÇÕES E OBS ---
                st.markdown("#### 🗒️ Anotações e Observações do Convênio")
                st.text_area(
                    "Observações registradas para este convênio:",
                    value=str(obter_valor(resultado, 'ANOTACOES OBS', padrao="Sem observações registradas.")).strip(),
                    height=180,
                    disabled=True
                )

                st.markdown("---")
                st.markdown("#### 📋 Quadro Geral de Alertas por Convênio (Base Completa)")

                colunas_desejadas = [
                    "Instrumento",
                    "ALERTA de Execucao Financeira",
                    "ALERTA Sem Desembolso",
                    "ALERTA Sem Pgt + 150 Dias",
                    "Acordao TCU1203",
                    "Grau de Prioridade"
                ]
                colunas_reais_tabela = [
                    mapa_colunas[normalizar_texto(c)]
                    for c in colunas_desejadas
                    if normalizar_texto(c) in mapa_colunas
                ]

                df_alertas = df[colunas_reais_tabela].copy()

                apenas_com_alerta = st.checkbox("Mostrar apenas convênios com alertas ativos", value=False)
                if apenas_com_alerta and len(colunas_reais_tabela) > 1:
                    cols_verificar = colunas_reais_tabela[1:]
                    mascara = df_alertas[cols_verificar].apply(
                        lambda linha: any(
                            pd.notna(v) and str(v).strip() not in ["", "-", "0", "nan", "None", "Não"]
                            for v in linha
                        ),
                        axis=1
                    )
                    df_alertas = df_alertas[mascara]

                st.dataframe(df_alertas, use_container_width=True, hide_index=True)

            elif "📈 Painel Gerencial" in menu_blocos:
                st.markdown("### 📊 Visão Consolidada da Carteira")

                # Identifica nomes reais das colunas necessárias
                col_fiscal = mapa_colunas.get(normalizar_texto("Tecnico / Analista"))
                col_pc_inf = mapa_colunas.get(normalizar_texto("PC Informatizada"))
                col_mod = mapa_colunas.get(normalizar_texto("Modalidade"))
                col_sit = mapa_colunas.get(normalizar_texto("Situacao"))
                col_dias_pc = mapa_colunas.get(normalizar_texto("Dias apos Envio da PC"))
                col_perc_pc = mapa_colunas.get(normalizar_texto("Percentual de Evolucao da Analise PC"))
                col_prop = mapa_colunas.get(normalizar_texto("Nome Proponente"))
                col_uf = mapa_colunas.get(normalizar_texto("UF"))

                # Seletor de Modalidade para as contagens gerenciais (não afeta o quadro de fiscais)
                filtro_modalidade = st.radio(
                    "Selecione a Modalidade para análise:",
                    ["Convênio", "Outras Modalidades"],
                    horizontal=True
                )

                if col_mod:
                    mask_convenio = df[col_mod].astype(str).apply(lambda x: "convenio" in normalizar_texto(x))
                    if filtro_modalidade == "Convênio":
                        df_filtrado_mod = df[mask_convenio].copy()
                    else:
                        df_filtrado_mod = df[~mask_convenio].copy()
                else:
                    df_filtrado_mod = df.copy()

                col_g1, col_g2, col_g3 = st.columns(3)

                               # 1. LISTA DOS FISCAIS COM NÚMERO DE CONVÊNIOS + FILTRO DE SITUAÇÃO
                with col_g1:
                    st.markdown("#### 👮 Convênios por Fiscal")
                    if col_fiscal:
                        df_base_fiscais = df[mask_convenio].copy() if col_mod else df.copy()

                        if col_sit:
                            df_base_fiscais["_Sit_Limpa"] = (
                                df_base_fiscais[col_sit]
                                .fillna("Não Informado")
                                .astype(str)
                                .str.strip()
                                .replace({"": "Não Informado", "nan": "Não Informado", "None": "Não Informado"})
                            )
                            opcoes_sit = ["Todas as Situações"] + sorted(df_base_fiscais["_Sit_Limpa"].unique().tolist())
                            sit_fiscal_sel = st.selectbox("Filtrar situação (Fiscais):", opcoes_sit, key="filtro_sit_fiscal")

                            if sit_fiscal_sel != "Todas as Situações":
                                df_base_fiscais = df_base_fiscais[df_base_fiscais["_Sit_Limpa"] == sit_fiscal_sel]

                        s_fiscal = df_base_fiscais[col_fiscal].fillna("Não Identificado").astype(str).str.strip()
                        s_fiscal = s_fiscal.replace({"": "Não Identificado", "nan": "Não Identificado", "None": "Não Identificado"})
                        df_fiscais = s_fiscal.value_counts().reset_index()
                        df_fiscais.columns = ["Fiscal / Analista", "Qtd. Convênios"]
                        total_row = pd.DataFrame([{"Fiscal / Analista": "Total Geral", "Qtd. Convênios": int(df_fiscais["Qtd. Convênios"].sum())}])
                        df_fiscais = pd.concat([df_fiscais, total_row], ignore_index=True)
                        st.dataframe(df_fiscais, use_container_width=True, hide_index=True)


                # 2. CONTAGEM POR TIPO DE ANÁLISE DE PC (FILTRADO PELA MODALIDADE ESCOLHIDA)
                with col_g2:
                    st.markdown(f"#### 💻 Tipo de Análise ({filtro_modalidade})")
                    if col_pc_inf:
                        s_pc = df_filtrado_mod[col_pc_inf].fillna("Não Informado").astype(str).str.strip()
                        s_pc = s_pc.replace({"": "Não Informado", "nan": "Não Informado", "None": "Não Informado"})
                        s_pc = s_pc.replace({"Sim": "Informatizada", "SIM": "Informatizada", "Não": "Convencional", "NÃO": "Convencional", "Nao": "Convencional"})
                        df_tipo_pc = s_pc.value_counts().reset_index()
                        df_tipo_pc.columns = ["Tipo de Análise", "Qtd."]
                        total_pc = pd.DataFrame([{"Tipo de Análise": "Total Geral", "Qtd.": int(df_tipo_pc["Qtd."].sum())}])
                        df_tipo_pc = pd.concat([df_tipo_pc, total_pc], ignore_index=True)
                        st.dataframe(df_tipo_pc, use_container_width=True, hide_index=True)

                # 3. CONTAGEM POR SITUAÇÃO (FILTRADO PELA MODALIDADE ESCOLHIDA)
                with col_g3:
                    st.markdown(f"#### 📑 Situação ({filtro_modalidade})")
                    if col_sit:
                        s_sit = df_filtrado_mod[col_sit].fillna("Não Informado").astype(str).str.strip()
                        s_sit = s_sit.replace({"": "Não Informado", "nan": "Não Informado", "None": "Não Informado"})
                        df_sit_conv = s_sit.value_counts().reset_index()
                        df_sit_conv.columns = ["Situação", "Qtd."]
                        total_sit = pd.DataFrame([{"Situação": "Total Geral", "Qtd.": int(df_sit_conv["Qtd."].sum())}])
                        df_sit_conv = pd.concat([df_sit_conv, total_sit], ignore_index=True)
                        st.dataframe(df_sit_conv, use_container_width=True, hide_index=True)

                # 4. FILA DE PRIORIZAÇÃO POR FISCAL (FILTRADO PELA MODALIDADE ESCOLHIDA)
                st.markdown("---")
                st.markdown(f"#### 🎯 Fila de Priorização de Análise ({filtro_modalidade})")
                st.caption("Ordenado por: **1º Maior tempo após envio da PC** | **2º Menor percentual de análise concluída**")

                if col_fiscal:
                    df_prio = df_filtrado_mod.copy()
                    df_prio["_Fiscal_Limpo"] = (
                        df_prio[col_fiscal]
                        .fillna("Não Identificado")
                        .astype(str)
                        .str.strip()
                        .replace({"": "Não Identificado", "nan": "Não Identificado", "None": "Não Identificado"})
                    )

                    lista_fiscais_filtro = ["Todos os Fiscais"] + sorted(df_prio["_Fiscal_Limpo"].unique().tolist())
                    fiscal_selecionado = st.selectbox("Selecione o Fiscal / Analista para priorizar:", lista_fiscais_filtro)

                    if fiscal_selecionado != "Todos os Fiscais":
                        df_prio = df_prio[df_prio["_Fiscal_Limpo"] == fiscal_selecionado]

                    if col_dias_pc:
                        df_prio["_dias_num"] = pd.to_numeric(
                            df_prio[col_dias_pc].astype(str).str.replace(",", ".").str.strip(),
                            errors="coerce"
                        ).fillna(-1)
                    else:
                        df_prio["_dias_num"] = -1

                    if col_perc_pc:
                        df_prio["_perc_num"] = df_prio[col_perc_pc].apply(converter_percentual)
                    else:
                        df_prio["_perc_num"] = 0.0

                    df_prio = df_prio.sort_values(by=["_dias_num", "_perc_num"], ascending=[False, True])

                    cols_exibir = ["Instrumento", "_Fiscal_Limpo"]
                    if col_mod and col_mod in df_prio.columns:
                        cols_exibir.append(col_mod)
                    for c_opt in [col_uf, col_prop, col_sit, col_dias_pc, col_perc_pc]:
                        if c_opt and c_opt in df_prio.columns:
                            cols_exibir.append(c_opt)

                    df_exibicao = df_prio[cols_exibir].rename(columns={"_Fiscal_Limpo": "Fiscal / Analista"})
                    st.dataframe(df_exibicao, use_container_width=True, hide_index=True)



            # --- RODAPÉ DISCRETO PADRONIZADO ---
            st.markdown("---")
            st.markdown(
                "<p style='text-align:right; font-size:12px; color:gray;'>Bartolomeu Lima - Corecon-ES 1541</p>",
                unsafe_allow_html=True
            )
