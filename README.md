# Analizador de arquitectura y calidad de microservicios

Herramienta local que analiza repositorios de GitLab o GitHub y genera documentación HTML navegable: arquitectura de cada servicio, relaciones entre servicios, posibles bugs y actividad reciente en Git.

Se lanza con un doble clic, trabaja en tu máquina y solo lee los repositorios: no ejecuta su código, no los modifica y no sube nada a ningún sitio, salvo que actives expresamente los agentes LLM.

```
run-analysis.bat 1118
```

## Qué obtienes

Al terminar se abre un índice desde el que se llega a todo:

| Documento | Contenido |
|---|---|
| Índice del análisis | Ranking de los microservicios más trabajados, enlaces a todos los documentos y lista seleccionable de posibles bugs |
| Informe global | Visión de conjunto: servicios, tecnologías, relaciones candidatas entre servicios y puntuaciones de calidad |
| Ficha técnica (una por servicio) | Lenguajes, estructura, dependencias, endpoints, configuración, persistencia, integraciones y catálogo de clases Java |
| Posibles bugs (uno por servicio) | Cada candidato con su prioridad, archivo, línea, fragmento de código y explicación |
| Histórico de Git (global y por servicio) | Ramas con actividad reciente, commits por autor y pushes por usuario |
| Informe multiagente (global y por servicio) | Qué análisis se ejecutaron, contradicciones detectadas entre ellos y, si están activos, las interpretaciones del LLM |

Todos los documentos son HTML estático con enlaces relativos: la carpeta `reports` se puede copiar o compartir y sigue funcionando sin conexión. `reports/index.html` enlaza todos los análisis que hayas hecho, el más reciente primero.

## Puesta en marcha

Requisitos: Windows con PowerShell 5.1 o superior, Python 3.10 o superior, Git for Windows y un token de lectura de GitLab (`read_api`, `read_repository`) o GitHub ([configuración](#github-configurar-token-y-owner)).

1. Clona este repositorio.
2. Haz doble clic en `run-analysis.bat`.
3. La primera vez se crea `.env` y se abre en el Bloc de notas: pon tu `GITLAB_TOKEN` o `GITHUB_TOKEN` (consulta la configuración de cada proveedor), guarda y cierra.
4. Selecciona GitLab o GitHub. Agent muestra los grupos u owners accesibles. Si `GITLAB_GROUP_ID` está configurado, Enter lo mantiene como opción predeterminada; puedes elegir otro grupo.
5. Elige todos los repositorios/microservicios del grupo o selecciona algunos por número. También puedes indicar directamente el ID del grupo en la línea de comandos para omitir la selección de grupo.

El lanzador se encarga del resto: prepara el entorno Python, instala dependencias, arranca la API local, permite seleccionar grupo y repositorios/microservicios y abre la documentación.

```
run-analysis.bat                 muestra los grupos GitLab y permite seleccionar repositorios
run-analysis.bat 1118            usa el grupo 1118 y permite elegir sus repositorios
run-analysis.bat 1118 -Llm claude -Model claude-sonnet-5-5     con agentes LLM
run-analysis.bat -ListModels     lista los modelos del proveedor LLM configurado
```

Durante el análisis se ve una barra de progreso y una línea por repositorio terminado. Los informes de cada servicio se descargan en cuanto están listos.

## Configuración (`.env`)

| Variable | Para qué sirve | Por defecto |
|---|---|---|
| `GITLAB_BASE_URL` | URL de tu GitLab | `https://gitlab.com` |
| `GITLAB_TOKEN` | Token de lectura. Obligatorio | |
| `GITLAB_GROUP_ID` | Grupo que se analiza si no se pasa como argumento | |
| `REPORT_DIR` | Carpeta donde se guardan los informes | `reports` |
| `ANALYSIS_NAME` | Nombre del análisis; si se deja vacío se genera con el grupo y la fecha | |
| `ANALYSIS_CACHE` | Reutilizar el análisis de los repositorios que no han cambiado | `true` |
| `ACTIVITY_DAYS` | Días que se consideran "actividad reciente" en Git | `90` |
| `LLM_AGENTS_ENABLED` | Activar los agentes LLM | `false` |

El token se lee de `.env` en cada ejecución. No se guarda en la base de datos, ni en las URLs o argumentos de Git, ni en los informes. `.env` está excluido de Git.

## Ejecuciones repetidas

El análisis de cada repositorio se guarda en `workspaces/_cache`. En la siguiente ejecución, los repositorios cuyo último commit no ha cambiado aparecen como `REUTILIZADO`: no se clonan ni se analizan, y su ficha, su informe multiagente y su expediente de bugs se copian tal cual.

Lo que se genera siempre de nuevo es el histórico de Git y los documentos globales, incluido el índice con el ranking, porque la actividad cambia aunque el código no lo haga.

Si un análisis se interrumpe, al relanzarlo continúa a partir de lo que ya estaba hecho. Para forzar un análisis completo, pon `ANALYSIS_CACHE=false` o borra `workspaces/_cache`. La caché también se descarta al actualizar la herramienta o al cambiar de proveedor o modelo LLM.

## Qué se analiza

**Por repositorio**

- Inventario: lenguajes, estructura, manifiestos de dependencias, configuración y despliegue.
- Arquitectura: endpoints candidatos, modelos de datos, migraciones, integraciones (bases de datos, mensajería, APIs externas), indicadores de seguridad y tests detectables.
- Comportamiento: operaciones, ramas, validaciones, errores y cambios de estado que se deducen del código.
- Java y Spring: clases, métodos, llamadas, inyección de dependencias, endpoints, listeners y productores Kafka, sentencias SQL y contratos Avro o Protocol Buffers.
- Calidad: puntuación de 0 a 100 y candidatos a bug, entre ellos excepciones ignoradas, comparaciones sospechosas con nulos, marcadores `TODO`/`FIXME`, uso de `assert` y posibles credenciales literales.
- Actividad en Git, consultando la API del proveedor: ramas con commits recientes, commits por autor y pushes por usuario.

**Entre repositorios**

- Topics de Kafka con sus productores y consumidores candidatos.
- Contratos que aparecen en más de un servicio.
- Ranking de servicios por commits, ramas recientes y pushes, y usuarios más activos.

**Validación cruzada**

Los resultados de unos análisis se comparan con los de otros y las discrepancias se muestran en el informe multiagente. Por ejemplo: Kafka o endpoints que detecta el analizador Java y no el de arquitectura, o hallazgos que apuntan a archivos que no están en el inventario. Si los agentes LLM están activos, también se comprueba que cada archivo y línea que citan existe de verdad.

## Agentes LLM (opcional)

Están desactivados por defecto y la herramienta es plenamente útil sin ellos. Al activarlos se añaden análisis LLM: interpretación funcional, Bug Hunter (búsqueda de defectos adicionales con escenario y evidencia), revisión de candidatos heurísticos, explicación de arquitectura y correlación de flujos entre servicios.

Funcionan sobre LangChain, así que el proveedor y el modelo se eligen en `.env` sin tocar código:

```
LLM_AGENTS_ENABLED=true
LLM_PROVIDER=claude
LLM_MODEL=claude-sonnet-5-5
```

| Proveedor | `LLM_PROVIDER` | Clave en `.env` |
|---|---|---|
| OpenAI | `openai` | `OPENAI_API_KEY` |
| Claude (Anthropic) | `claude` | `ANTHROPIC_API_KEY` |
| Gemini (Google) | `gemini` | `GOOGLE_API_KEY` |
| Ollama (local) | `ollama` | No necesita. El modelo debe estar descargado con `ollama pull` |

Se pueden dejar varias claves puestas y cambiar solo `LLM_PROVIDER` y `LLM_MODEL`, o elegirlos al lanzar con `-Llm` y `-Model`. Si falta la clave específica se usa `LLM_API_KEY`.

`LLM_MODEL` es obligatorio y no tiene valor por defecto, porque los identificadores de modelo cambian con frecuencia. `run-analysis.bat -ListModels` muestra los que ofrece tu cuenta. Para comprobar la conexión con una llamada mínima:

```
.\.venv\Scripts\python.exe -m app.llm --test
```

Otras opciones: `OLLAMA_BASE_URL` (por defecto `http://127.0.0.1:11434`), `LLM_BASE_URL` para servicios compatibles con la API de OpenAI, `LLM_MAX_TOKENS` (8000), `LLM_TIMEOUT_SECONDS` (120) y `LLM_TEMPERATURE`.

**Privacidad.** Con los agentes LLM activos se envían al proveedor elegido resultados del análisis y fragmentos de código. Antes de enviarlos se redactan contraseñas, claves y tokens reconocibles, pero el resto del código viaja tal cual. Si eso no es aceptable para tu código, usa Ollama, que se ejecuta en local, o deja los agentes desactivados.

**Fiabilidad.** Lo que escribe el LLM es una interpretación, no un hecho comprobado, y así se etiqueta en los informes. Si un agente LLM falla, el resto del análisis termina igualmente y el error queda registrado.

## Cómo funciona por dentro

Cada análisis es un *agente*: un módulo con una única responsabilidad que declara de qué otros depende. Un supervisor calcula el orden de ejecución a partir de esas dependencias. Los agentes no se llaman entre sí: publican su resultado como un mensaje JSON con estado, evidencias y errores en un almacén compartido, que queda en `workspaces/<id>/agent-runs/`.

| Grupo | Agentes | Usa IA |
|---|---|---|
| Análisis estático | `inventory`, `deep_analysis`, `functional_analysis`, `java_analysis`, `quality_analysis`, `integration_analysis` | No |
| Actividad en Git | `activity_analysis`, `group_activity` | No |
| Validación cruzada | `cross_validation`, `group_cross_validation` | No |
| Interpretación y Bug Hunter | `llm_functional_interpretation`, `llm_bug_hunter`, `llm_bug_review`, `llm_architecture_explanation`, `llm_evidence_correlation` | Sí, opcional |
| Documentación | `repository_report`, `group_report` | No |

Conviene no sobreentender el término: los agentes LLM son interpretativos y opcionales; el Bug Hunter añade candidatos basados en razonamiento del modelo, con evidencia validada contra archivos y líneas existentes. El supervisor sigue un plan fijo y los agentes no dialogan entre ellos.

Si falla un agente obligatorio, ese repositorio se marca como fallido y el análisis continúa con los demás. Si falla o se omite uno opcional (LLM, actividad, validación), el repositorio se completa sin esa parte.

Para añadir un análisis nuevo, crea una clase que herede de `AnalyzerAgent` en `app/agents/` con su `name`, sus `requires` y su método `run`, y regístrala en `default_supervisor()` (`app/supervisor.py`).

## Límites

- **Es análisis estático.** No se ejecuta la aplicación, ni sus tests, ni SQL, ni compilaciones. Nada de lo que aparece en los informes está comprobado en ejecución.
- **Los posibles bugs son indicios.** Se detectan por patrones y habrá falsos positivos y falsos negativos. Requieren revisión de una persona.
- **La puntuación de calidad es orientativa.** Sirve para comparar servicios entre sí; no es una certificación ni una probabilidad de fallo.
- **El análisis de Java es heurístico.** No sustituye al compilador y puede perder o malinterpretar construcciones complejas.
- **Las relaciones entre servicios son candidatas.** Que un servicio produzca en un topic y otro consuma de uno con el mismo nombre no demuestra que estén conectados ni que sus mensajes sean compatibles.
- **El histórico de Git existe para grupos GitLab y selecciones GitHub** y cubre la ventana configurada. Los pushes salen de los eventos del proveedor, que tienen retención y cobertura limitadas. Commits y pushes identifican a las personas de forma distinta (nombre en Git frente a cuenta del proveedor).
- **Solo se analiza la rama por defecto** de cada repositorio, en su último commit.
- **El botón "Enviar" de la selección de bugs todavía no hace nada.** La lista y la selección funcionan; el envío está pendiente (ver `docs/NEXT_STEPS.md`).
- **El lanzador es para Windows.** En otros sistemas la API funciona, pero hay que arrancarla y usarla a mano.

## Uso de la API

El lanzador usa una API local en `http://127.0.0.1:8001`, con documentación interactiva en `/docs`. Se puede usar directamente, por ejemplo para analizar repositorios que no están en GitLab:

```
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

| Operación | Endpoint |
|---|---|
| Listar grupos visibles de GitLab | `GET /api/gitlab/groups` |
| Listar repositorios de un grupo | `GET /api/gitlab/groups/{group_id}/projects` |
| Analizar todos o proyectos seleccionados de un grupo | `POST /api/gitlab/groups/{group_id}/analysis` (`project_ids` opcional) |
| Analizar una lista de hasta 100 repositorios (`name`, `git_url` HTTPS) | `POST /api/analysis-groups` |
| Analizar un único repositorio | `POST /api/projects` |
| Progreso de un análisis | `GET /api/analysis-groups/{id}/progress` |
| Resultado completo en JSON | `GET /api/analysis-groups/{id}/analysis` |
| Estado de cada agente | `GET /api/analysis-groups/{id}/agent-runs` |
| Índice de documentación | `GET /api/analysis-groups/{id}/documentation/index.html` |
| Configuración LLM activa, sin claves | `GET /api/llm` |
| Modelos del proveedor | `GET /api/llm/models` |

Con una lista manual de repositorios no hay histórico de Git, porque esos datos salen de la API del proveedor.

## Estructura del proyecto

```
run-analysis.bat            único punto de entrada
run-analysis.ps1            flujo del lanzador
setup-windows.ps1           preparación del entorno Python
app/
  main.py                   API y gestión de trabajos
  gitlab.py                 descubrimiento de proyectos del grupo
  analysis_orchestrator.py  clonado, caché, progreso y llamada al supervisor
  supervisor.py             planificación y ejecución de agentes
  agents/                   agentes: estáticos, actividad, LLM, validación y documentación
  communication/            mensajes entre agentes y almacén compartido
  llm.py                    cliente LLM sobre LangChain
  *_analysis.py             lógica de cada analizador
  rich_report.py, documentation.py, agent_report.py, bug_report.py, reports_index.py   generación de HTML
tests/                      pruebas automáticas
workspaces/                 clones, resultados y caché (no se versiona)
reports/                    documentación descargada (no se versiona)
```

## Desarrollo

```
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest
.\.venv\Scripts\python.exe -m pytest
```

Las pruebas no necesitan red, ni GitLab, ni claves de ningún proveedor: usan repositorios de ejemplo y respuestas simuladas. Eso significa que la integración con un GitLab real y con cada proveedor LLM depende de tu entorno; la forma de comprobarla es ejecutar un análisis y, para el LLM, `python -m app.llm --test`.

Si algo falla al lanzar, el mensaje aparece en la ventana y el detalle de la API queda en `logs/api.stderr.log`.

## Desarrollo autónomo con Claude Code

Para arrancar o reanudar la implementación del backlog con Claude Code, consulta [`docs/CLAUDE_CODE_STARTUP.md`](docs/CLAUDE_CODE_STARTUP.md). Incluye cómo clonar/actualizar el repositorio, iniciar Claude Code, el prompt inicial de ejecución autónoma y cómo reanudar desde el checkpoint.


### Descargar repositorios sin análisis (Windows)

```bat
run-analysis.bat -DownloadOnly
run-analysis.bat 1118 -DownloadOnly
```

Sin ID se muestra el selector de grupos. Se listan los repositorios activos del grupo y sus subgrupos antes de descargar. Selecciona números separados por comas, A para todos o 0 para cancelar. Solo se descargan los elegidos, sin iniciar la API, agentes ni generar informes. Los clones se guardan en `workspaces/downloads-*/<numero>-<nombre>/source`. Cada ejecución crea una carpeta nueva. Se usa el clonado superficial habitual (rama por defecto, sin submódulos). Si algún clon falla, se continúa con los demás y se devuelve código 1. Se requiere el token GitLab habitual.


### Menú principal y buscador global

Ejecuta `run-analysis.bat` sin argumentos para abrir el menú (análisis, descarga, búsqueda, análisis local, modelos o salida). La opción 3 lista los repositorios activos del grupo y subgrupos, permite seleccionarlos y descarga únicamente los elegidos, luego permite repetir búsquedas sobre esos mismos clones sin volver a descargarlos. Enter termina la búsqueda.

```bat
run-analysis.bat 1118 -Search
run-analysis.bat 1118 -SearchText "customerId"
```

La búsqueda es literal, parcial (como LIKE %texto%), sin distinguir mayúsculas, sobre archivos de texto versionados de la rama descargada; excluye binarios y no ejecuta código ni IA. Muestra repositorio, archivo, línea y contenido y guarda un HTML por consulta en la carpeta de descarga. Los errores de descarga se indican en consola; la búsqueda utiliza únicamente los clones correctos.


## Agent personalizado y Laravel Tinker

El menú de Windows incluye las opciones 6 (Agent personalizado) y 7 (Laravel Tinker). Ambas solicitan una carpeta local y no requieren GitLab.

```powershell
.\run-analysis.ps1 -LocalPath "C:\proyectos\mi-app" -CustomAgent
.\run-analysis.ps1 -LocalPath "C:\proyectos\mi-app" -Tinker
```

Configura LLM_PROVIDER, LLM_MODEL y la clave correspondiente para el agente. Cada escritura, comando y ejecución de Tinker requiere confirmación. El agente mantiene historial durante la sesión, con un máximo de 20 pasos por instrucción. Ctrl+C cancela la sesión. Tinker detecta artisan y Sail; si hay Compose, solicita el nombre del servicio. La consola interactiva conserva su estado; las invocaciones del agente son independientes.

**Seguridad:** usa únicamente repositorios y bases de datos de desarrollo de confianza. Los comandos no están aislados y pueden acceder fuera del directorio. La advertencia de producción no verifica la conexión real. Los fragmentos se envían al proveedor LLM con redacción heurística, no garantizada. No uses secretos ni datos personales. La salida de Tinker se muestra en consola; el agente recibe el código de salida.


### Agent Core v2

El agente personalizado utiliza un registro común de herramientas, búsqueda literal, lectura por líneas y validación de parámetros. Al arrancar se elige modo read (por defecto), write o runtime. Las modificaciones requieren aprobación del diff. El runtime es de confianza, no sandbox. Tinker automatizado devuelve salida y código de ejecución, pero solo permite PHP local con configuración SQLite de pruebas y sin caché de configuración; la comprobación no garantiza el entorno efectivo. Tinker interactivo conserva la selección de PHP/Sail/Compose y requiere comprobación humana.

```powershell
.\.venv\Scripts\python.exe -m app.custom_agent_cli --local-path C:\proyectos\app --mode read --persist
.\.venv\Scripts\python.exe -m app.custom_agent_cli --local-path C:\proyectos\app --resume ID
```

Escribe /multi y termina con /end para instrucciones multilínea. La persistencia es opcional: conserva tareas, resúmenes redactados y nombres de herramientas en SQLite, no las salidas completas. No introduzcas secretos. El registro no es una auditoría de seguridad inmutable. El análisis estático existente sigue separado.


## Agent Studio (interfaz web experimental)

Configura explícitamente los repositorios permitidos y un token local aleatorio de al menos 24 caracteres. En PowerShell:

```powershell
$env:AGENT_STUDIO_ROOTS = "C:\proyectos\mi-app;C:\proyectos\otro-servicio"
$env:AGENT_STUDIO_TOKEN = (.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))")
$env:AGENT_STUDIO_TOKEN
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Abre http://127.0.0.1:8001/studio e introduce el token. En Linux/macOS separa las rutas con dos puntos. La web explora archivos, busca símbolos Python, calcula impacto aproximado y consulta el proveedor LLM configurado previa autorización. No permite escrituras ni ejecución, tampoco mantiene contexto entre peticiones de chat. No la publiques en Internet ni detrás de un proxy: el resto de la API histórica no comparte esta autenticación. La redacción de secretos es heurística. Usa únicamente repositorios autorizados.

### Inicio de Agent Studio con doble clic (Windows)

Haz doble clic en `run-studio.bat`. El lanzador instala o actualiza las dependencias cuando es necesario, arranca un servidor exclusivo de Studio en 127.0.0.1 con un puerto libre y abre el navegador con un token temporal. No necesita GitLab ni introducir el token manualmente. Por defecto autoriza únicamente el propio repositorio Agent; configura `AGENT_STUDIO_ROOTS` en .env (rutas separadas por punto y coma) para trabajar con otros proyectos. Para usar IA configura también tu proveedor y modelo. Cierra la ventana del lanzador o pulsa Ctrl+C para detener el servidor. El servidor dedicado no expone las rutas antiguas de FastAPI. Requiere Python instalado y conexión a Internet para instalar dependencias la primera vez.


## GitHub: configurar token y owner

GitLab sigue funcionando como antes. Para analizar, descargar o buscar código de GitHub desde el lanzador Windows, añade estas variables a tu archivo local `.env` (si ya existía, no se sobrescribe):

```dotenv
GIT_PROVIDER=github
GITHUB_BASE_URL=https://github.com
GITHUB_API_URL=https://api.github.com
GITHUB_TOKEN=
GITHUB_OWNER=juanfranciscofernandezherreros
```

### 1. Obtener GITHUB_TOKEN

1. Inicia sesión en GitHub con la cuenta que tiene acceso a los repositorios.
2. Abre [Settings → Developer settings → Personal access tokens → Fine-grained tokens](https://github.com/settings/personal-access-tokens/new).
3. Pulsa **Generate new token**. Nombre sugerido: Agent local, y elige una caducidad razonable.
4. En **Resource owner** selecciona tu usuario o la organización que posee los repositorios.
5. En **Repository access** elige **Only select repositories** y los repositorios que analizarás (o All repositories si realmente lo necesitas).
6. En **Repository permissions** configura **Contents: Read-only** y **Metadata: Read-only** (normalmente automático). No concedas escritura.
7. Genera el token y cópialo inmediatamente; GitHub no vuelve a mostrarlo. Pégalo después de `GITHUB_TOKEN=` en el archivo `.env`, sin subirlo al repositorio ni compartirlo.
8. Si la organización exige aprobación o SSO, completa ese proceso. Los fine-grained tokens están limitados a un resource owner; para repositorios de otras organizaciones puede ser necesario cambiar el token. Si el acceso como colaborador externo no está soportado, consulta la política de tu organización y la [documentación oficial de tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens).

### 2. Obtener GITHUB_OWNER

El owner es el primer componente de la URL de un repositorio: en
`https://github.com/juanfranciscofernandezherreros/agent` es
`juanfranciscofernandezherreros` (no `agent`, ni un ID numérico, ni la URL completa).
Para organizaciones, usa el login de la organización. Puedes dejarlo vacío y elegir
en el menú, seleccionar Introducir repositorio para indicar owner/repo o una URL, o usar `~all` para todos los repositorios visibles, `~personal` para los propios
y `~shared` para los repositorios de colaboración. El catálogo se obtiene de los
repositorios accesibles al token; no incluye necesariamente todos los repositorios públicos de Internet.

### 3. Ejecutar

```bat
run-analysis.bat
run-analysis.bat -Provider GitHub -Owner juanfranciscofernandezherreros
run-analysis.bat -Provider GitHub -RepositoryUrl https://github.com/juanfranciscofernandezherreros/agent
run-analysis.bat -Provider GitHub -DownloadOnly
run-analysis.bat -Provider GitHub -Search
run-analysis.bat -Provider GitHub -SearchText "customerId"
run-analysis.bat 1118 -Provider GitLab
```

El selector permite analizar todos o algunos repositorios. El clonado superficial,
el buscador literal local, los agentes estáticos y LLM opcionales, la caché y los
informes HTML son los mismos para ambas plataformas. Se omiten repositorios archivados
o deshabilitados. No se ejecuta código de los repositorios ni se escribe en GitHub.
Para GitHub Enterprise Server, configura GITHUB_BASE_URL con el servidor HTTPS y
GITHUB_API_URL vacío (se deriva /api/v3) o esa URL exacta.

La API local ofrece `GET /api/github/owners`, `GET /api/github/owners/{owner}/repositories`
y `POST /api/github/owners/{owner}/analysis` (project_ids opcional).

**Histórico:** los commits se deduplican por SHA entre ramas visibles, con límites de
consulta (100 ramas, 5.000 commits, 150 páginas). Los pushes son eventos observados,
no un histórico completo de los 90 días solicitados; pueden faltar eventos por
retención, permisos o límites de GitHub. El número de commits empujados puede ser
desconocido. Se indica cobertura parcial en los informes. No se recopilan webhooks.


### GitHub en Agent Studio (Agent Core v2)

Ejecuta `run-studio.bat`; el navegador se conecta automáticamente con el token **local de Studio** (no con el PAT). Si hace falta, usa el token temporal mostrado por el lanzador. Cambia el selector **Proveedor de repositorios** a GitHub. Las credenciales de GitHub
se leen del mismo `.env`; nunca se introducen en el navegador. Si cambias `.env`,
reinicia Studio.

El catálogo, búsqueda por nombre, descarga, búsqueda literal local, SDD, Bug Hunter,
seguridad, tests, agente personalizado y análisis de arquitectura/calidad/funcional
comparten los flujos existentes. También se ofrece búsqueda remota indexada de código,
impacto entre servicios, exploración de archivos, ramas/etiquetas, historial, comparación
y blame (GraphQL de GitHub). La búsqueda indexada no es exhaustiva: consulta hasta 100
repositorios y 500 resultados de la rama por defecto, sujeta a permisos y rate limits.
Para una búsqueda literal usa la opción que descarga los repositorios seleccionados.
El historial de todas las referencias en Studio es parcial (hasta 20 ramas más la
principal y 100 commits por rama). La comparación de GitHub usa el merge base,
no una comparación directa de árboles como GitLab; algunos diffs pueden omitirse.
