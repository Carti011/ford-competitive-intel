import { useState, useEffect } from 'react'
import './App.css'

const API = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

// ─── Configuração dos veículos suportados ────────────────────────────────────

const MARCAS = {
  ford:       { label: 'Ford',       modelo: 'ranger', versao: 'raptor'     },
  toyota:     { label: 'Toyota',     modelo: 'hilux',  versao: 'gr-s'       },
  volkswagen: { label: 'Volkswagen', modelo: 'amarok', versao: 'v6 extreme' },
}

// ─── Schema da ficha técnica (grupos + campos) ────────────────────────────────

const GRUPOS_FICHA = [
  {
    titulo: 'Motorização',
    campos: ['motor', 'cilindrada_cm3', 'potencia_cv', 'potencia_kw', 'potencia_rpm',
             'torque_nm', 'torque_kgfm', 'torque_rpm'],
  },
  {
    titulo: 'Transmissão e Tração',
    campos: ['transmissao', 'tracao'],
  },
  {
    titulo: 'Suspensão e Freios',
    campos: ['suspensao_dianteira', 'suspensao_traseira', 'amortecedores',
             'freios_dianteiros', 'freios_traseiros'],
  },
  {
    titulo: 'Rodas e Pneus',
    campos: ['rodas', 'pneus'],
  },
  {
    titulo: 'Desempenho',
    campos: ['zero_cem_kmh', 'velocidade_maxima_kmh', 'modos_conducao',
             'modos_amortecedor', 'modos_escapamento'],
  },
  {
    titulo: 'Dimensões',
    campos: ['comprimento_mm', 'largura_mm', 'largura_com_espelho_mm', 'altura_mm',
             'distancia_eixos_mm', 'vao_livre_solo_mm', 'angulo_ataque', 'angulo_saida',
             'bitola_mm'],
  },
  {
    titulo: 'Capacidades e Pesos',
    campos: ['capacidade_cacamba_litros', 'tanque_litros', 'peso_ordem_marcha_kg',
             'pbt_kg', 'carga_util_kg'],
  },
  {
    titulo: 'Equipamentos',
    campos: ['farois', 'direcao'],
  },
]

const LABELS = {
  motor: 'Motor',
  cilindrada_cm3: 'Cilindrada (cm³)',
  potencia_cv: 'Potência (cv)',
  potencia_kw: 'Potência (kW)',
  potencia_rpm: 'RPM potência',
  torque_nm: 'Torque (Nm)',
  torque_kgfm: 'Torque (kgfm)',
  torque_rpm: 'RPM torque',
  transmissao: 'Transmissão',
  tracao: 'Tração',
  suspensao_dianteira: 'Suspensão dianteira',
  suspensao_traseira: 'Suspensão traseira',
  amortecedores: 'Amortecedores',
  freios_dianteiros: 'Freios dianteiros',
  freios_traseiros: 'Freios traseiros',
  rodas: 'Rodas',
  pneus: 'Pneus',
  zero_cem_kmh: '0–100 km/h (s)',
  velocidade_maxima_kmh: 'Vel. máxima (km/h)',
  modos_conducao: 'Modos de condução',
  modos_amortecedor: 'Modos de amortecedor',
  modos_escapamento: 'Modos de escapamento',
  comprimento_mm: 'Comprimento (mm)',
  largura_mm: 'Largura s/ espelho (mm)',
  largura_com_espelho_mm: 'Largura c/ espelho (mm)',
  altura_mm: 'Altura (mm)',
  distancia_eixos_mm: 'Entre-eixos (mm)',
  vao_livre_solo_mm: 'Vão livre solo (mm)',
  angulo_ataque: 'Ângulo de ataque',
  angulo_saida: 'Ângulo de saída',
  bitola_mm: 'Bitola (mm)',
  capacidade_cacamba_litros: 'Caçamba (L)',
  tanque_litros: 'Tanque (L)',
  peso_ordem_marcha_kg: 'Peso em ordem de marcha (kg)',
  pbt_kg: 'PBT (kg)',
  carga_util_kg: 'Carga útil (kg)',
  farois: 'Faróis',
  direcao: 'Direção',
}

// ─── Schema da tabela comparativa ────────────────────────────────────────────
// direcao: 'higher' = maior é melhor, 'lower' = menor é melhor, 'neutral' = só info
// raiz: true = campo direto no objeto veículo (não dentro de especificacoes)

const CAMPOS_COMP = [
  { chave: 'preco_brl',                 label: 'Preço (R$)',            direcao: 'lower',   raiz: true },
  { chave: 'motor',                     label: 'Motor',                 direcao: 'neutral' },
  { chave: 'cilindrada_cm3',            label: 'Cilindrada (cm³)',      direcao: 'higher'  },
  { chave: 'potencia_cv',               label: 'Potência (cv)',         direcao: 'higher'  },
  { chave: 'potencia_kw',               label: 'Potência (kW)',         direcao: 'higher'  },
  { chave: 'torque_nm',                 label: 'Torque (Nm)',           direcao: 'higher'  },
  { chave: 'transmissao',               label: 'Transmissão',           direcao: 'neutral' },
  { chave: 'tracao',                    label: 'Tração',                direcao: 'neutral' },
  { chave: 'suspensao_dianteira',       label: 'Suspensão dianteira',   direcao: 'neutral' },
  { chave: 'suspensao_traseira',        label: 'Suspensão traseira',    direcao: 'neutral' },
  { chave: 'amortecedores',             label: 'Amortecedores',         direcao: 'neutral' },
  { chave: 'freios_dianteiros',         label: 'Freios dianteiros',     direcao: 'neutral' },
  { chave: 'freios_traseiros',          label: 'Freios traseiros',      direcao: 'neutral' },
  { chave: 'rodas',                     label: 'Rodas',                 direcao: 'neutral' },
  { chave: 'pneus',                     label: 'Pneus',                 direcao: 'neutral' },
  { chave: 'zero_cem_kmh',              label: '0–100 km/h (s)',        direcao: 'lower'   },
  { chave: 'velocidade_maxima_kmh',     label: 'Vel. máxima (km/h)',    direcao: 'higher'  },
  { chave: 'modos_conducao',            label: 'Modos de condução',     direcao: 'neutral' },
  { chave: 'modos_amortecedor',         label: 'Modos de amortecedor',  direcao: 'neutral' },
  { chave: 'comprimento_mm',            label: 'Comprimento (mm)',      direcao: 'neutral' },
  { chave: 'largura_mm',                label: 'Largura (mm)',          direcao: 'neutral' },
  { chave: 'altura_mm',                 label: 'Altura (mm)',           direcao: 'neutral' },
  { chave: 'distancia_eixos_mm',        label: 'Entre-eixos (mm)',      direcao: 'neutral' },
  { chave: 'vao_livre_solo_mm',         label: 'Vão livre solo (mm)',   direcao: 'higher'  },
  { chave: 'capacidade_cacamba_litros', label: 'Caçamba (L)',           direcao: 'higher'  },
  { chave: 'tanque_litros',             label: 'Tanque (L)',            direcao: 'higher'  },
  { chave: 'carga_util_kg',             label: 'Carga útil (kg)',       direcao: 'higher'  },
  { chave: 'peso_ordem_marcha_kg',      label: 'Peso (kg)',             direcao: 'lower'   },
  { chave: 'farois',                    label: 'Faróis',                direcao: 'neutral' },
]

// ─── Helpers ──────────────────────────────────────────────────────────────────

function obterValorComp(veiculo, campo) {
  if (campo.raiz) return veiculo[campo.chave]
  return veiculo.especificacoes?.[campo.chave]
}

function formatarValor(val) {
  if (val === null || val === undefined || val === '') return 'N/D'
  if (Array.isArray(val)) return val.join(', ')
  return String(val)
}

function formatarPreco(val) {
  if (!val) return 'N/D'
  return `R$ ${Number(val).toLocaleString('pt-BR', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`
}

/**
 * Calcula se a célula da Ford (e somente ela) tem vantagem ou desvantagem
 * em relação às outras colunas para o campo informado.
 * Retorna 'vantagem', 'desvantagem' ou null.
 */
function calcularDestaque(veiculos, indice, campo) {
  if (campo.direcao === 'neutral') return null
  if (veiculos[indice]?.marca?.toLowerCase() !== 'ford') return null

  const nums = veiculos.map(v => {
    const raw = obterValorComp(v, campo)
    if (raw === null || raw === undefined) return null
    const n = Number(raw)
    return isNaN(n) ? null : n
  })

  const meu = nums[indice]
  if (meu === null) return null

  const validos = nums.filter(v => v !== null)
  if (validos.length < 2) return null

  const max = Math.max(...validos)
  const min = Math.min(...validos)
  if (max === min) return null

  if (campo.direcao === 'higher') {
    if (meu === max) return 'vantagem'
    if (meu === min) return 'desvantagem'
  } else {
    if (meu === min) return 'vantagem'
    if (meu === max) return 'desvantagem'
  }
  return null
}

// ─── Componente: Ficha Técnica ────────────────────────────────────────────────

function FichaTecnica({ veiculo }) {
  const specs = veiculo.especificacoes ?? {}

  return (
    <div className="ficha">
      <div className="ficha-header">
        <div>
          <h2>{veiculo.marca} {veiculo.modelo} {veiculo.versao}</h2>
          <span className="ficha-ano">{veiculo.ano}</span>
        </div>
        <div className="ficha-preco">{formatarPreco(veiculo.preco_brl)}</div>
      </div>

      {GRUPOS_FICHA.map(grupo => {
        const linhas = grupo.campos.filter(
          chave => specs[chave] !== undefined && specs[chave] !== null && specs[chave] !== ''
        )
        if (linhas.length === 0) return null

        return (
          <div key={grupo.titulo} className="ficha-grupo">
            <h3>{grupo.titulo}</h3>
            <table className="ficha-tabela">
              <tbody>
                {linhas.map(chave => (
                  <tr key={chave}>
                    <td className="ficha-label">{LABELS[chave] ?? chave}</td>
                    <td className="ficha-valor">
                      {Array.isArray(specs[chave])
                        ? specs[chave].join(', ')
                        : String(specs[chave])}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      })}
    </div>
  )
}

// ─── Componente: Tela Busca ───────────────────────────────────────────────────

function TelaBusca() {
  const [marca, setMarca] = useState('ford')
  const [carregando, setCarregando] = useState(false)
  const [resultado, setResultado] = useState(null)
  const [erro, setErro] = useState(null)

  async function buscar() {
    const { modelo, versao } = MARCAS[marca]
    setCarregando(true)
    setErro(null)
    setResultado(null)
    try {
      const res = await fetch(`${API}/veiculos/coletar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ marca, modelo, versao }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail ?? `Erro ${res.status}`)
      }
      setResultado(await res.json())
    } catch (e) {
      setErro(e.message)
    } finally {
      setCarregando(false)
    }
  }

  const info = MARCAS[marca]
  const nomeVeiculo = `${info.modelo.charAt(0).toUpperCase()}${info.modelo.slice(1)} — ${info.versao.toUpperCase()}`

  return (
    <div className="tela-busca">
      <div className="busca-form">
        <div className="campo-grupo">
          <label htmlFor="marca-select">Montadora</label>
          <select
            id="marca-select"
            value={marca}
            onChange={e => { setMarca(e.target.value); setResultado(null); setErro(null) }}
          >
            {Object.entries(MARCAS).map(([k, v]) => (
              <option key={k} value={k}>{v.label}</option>
            ))}
          </select>
        </div>

        <div className="campo-grupo">
          <label>Veículo</label>
          <div className="veiculo-display">{nomeVeiculo}</div>
        </div>

        <button className="btn-buscar" onClick={buscar} disabled={carregando}>
          {carregando ? 'Buscando...' : 'Buscar Especificações'}
        </button>
      </div>

      {carregando && (
        <div className="estado-loading">
          <div className="spinner" />
          <p>Coletando dados do site oficial da montadora.<br />Pode levar até 30 segundos.</p>
        </div>
      )}

      {erro && (
        <div className="estado-erro">Erro: {erro}</div>
      )}

      {resultado && <FichaTecnica veiculo={resultado} />}
    </div>
  )
}

// ─── Componente: Tela Comparativo ─────────────────────────────────────────────

function TelaComparativo() {
  const [veiculos, setVeiculos] = useState([])
  const [carregando, setCarregando] = useState(true)
  const [erro, setErro] = useState(null)

  useEffect(() => {
    fetch(`${API}/veiculos`)
      .then(r => {
        if (!r.ok) throw new Error(`Erro ${r.status}`)
        return r.json()
      })
      .then(data => { setVeiculos(data); setCarregando(false) })
      .catch(e => { setErro(e.message); setCarregando(false) })
  }, [])

  if (carregando) {
    return (
      <div className="estado-loading">
        <div className="spinner" />
        <p>Carregando veículos...</p>
      </div>
    )
  }

  if (erro) {
    return <div className="estado-erro">Erro: {erro}</div>
  }

  if (veiculos.length === 0) {
    return (
      <div className="estado-vazio">
        <p>Nenhum veículo disponível para comparação.</p>
        <p>Use a aba <strong>Buscar</strong> para coletar os dados primeiro.</p>
      </div>
    )
  }

  // Um veículo por marca (o mais recente de cada), no máximo 3
  const porMarca = {}
  for (const v of veiculos) {
    const m = v.marca.toLowerCase()
    if (!porMarca[m]) porMarca[m] = v
  }
  const lista = Object.values(porMarca).slice(0, 3)

  return (
    <div className="tela-comp">
      <div className="comp-wrapper">
        <table className="comp-tabela">
          <thead>
            <tr>
              <th className="comp-th-attr">Atributo</th>
              {lista.map((v, i) => (
                <th key={i} className={`comp-th-col ${v.marca.toLowerCase() === 'ford' ? 'col-ford' : ''}`}>
                  <div className="col-marca">{v.marca}</div>
                  <div className="col-modelo">{v.modelo} {v.versao}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {CAMPOS_COMP.map(campo => {
              const valores = lista.map(v => obterValorComp(v, campo))
              const temAlgum = valores.some(v => v !== null && v !== undefined && v !== '')
              if (!temAlgum) return null

              return (
                <tr key={campo.chave}>
                  <td className="comp-attr">{campo.label}</td>
                  {lista.map((v, i) => {
                    const val = valores[i]
                    const destaque = calcularDestaque(lista, i, campo)
                    const cls = destaque === 'vantagem'
                      ? 'cel-vantagem'
                      : destaque === 'desvantagem'
                        ? 'cel-desvantagem'
                        : ''

                    const exibir = campo.chave === 'preco_brl'
                      ? formatarPreco(val)
                      : formatarValor(val)

                    return (
                      <td key={i} className={`comp-cel ${cls}`}>
                        {exibir}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ─── App principal ────────────────────────────────────────────────────────────

export default function App() {
  const [aba, setAba] = useState('busca')

  return (
    <div className="app">
      <header className="header">
        <div className="header-inner">
          <div className="header-marca">
            <span className="header-ford">FORD</span>
            <span className="header-titulo">Inteligência Competitiva</span>
          </div>
          <nav className="nav-abas">
            <button
              className={`aba ${aba === 'busca' ? 'aba-ativa' : ''}`}
              onClick={() => setAba('busca')}
            >
              Buscar
            </button>
            <button
              className={`aba ${aba === 'comparativo' ? 'aba-ativa' : ''}`}
              onClick={() => setAba('comparativo')}
            >
              Comparativo
            </button>
          </nav>
        </div>
      </header>

      <main className="main">
        {aba === 'busca' ? <TelaBusca /> : <TelaComparativo />}
      </main>
    </div>
  )
}
