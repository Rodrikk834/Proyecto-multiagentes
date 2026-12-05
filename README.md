<h1><b>Hacia una movilidad más inteligente:</b> simulación y evaluación de estrategias de control semafórico.</h1>
<sub>Katia Marlene Villarreal Alvarado | A00842228
<br>Regina Aguilar García  | A00841923
<br>Rodrigo Torres Muñiz | A01178645
<br>Rodrigo Peña González	| 
<br>Iván Burrola | </sub>

<h2>Introducción</h2>
El tráfico vehicular es uno de los retos que enfrentan las ciudades, especialmente en zonas donde varios cruces se conectan y reciben diferentes cantidades de vehículos a lo largo del día. Tomando en cuenta esto, el funcionamiento de los semáforos influye directamente en la circulación, ya que una distribución poco adecuada de los tiempos de paso puede provocar que se acumulen vehículos y aumenten los tiempos de espera. Los sistemas de control con tiempos fijos cuentan con ciclos establecidos que no necesariamente responden a los cambios en la demanda vehicular. Por esto, es que resulta importante analizar y evaluar otras opciones que permitan que los semáforos decidan qué hacer en base a las condiciones del tráfico.

Tomando en cuenta este contexto, el aprendizaje por refuerzo se ha convertido en una de las estrategias estudiadas para el control adaptativo de semáforos. Noaeen et al. [1] realizaron una revisión de investigaciones sobre el uso de aprendizaje por refuerzo en redes de tráfico con múltiples intersecciones, en la que identifican diferentes métodos y enfoques para mejorar el funcionamiento de estos sistemas. Por otra parte, Jiang et al. [2] presentan un método de aprendizaje por refuerzo multiagente que busca mejorar la comunicación entre intersecciones para coordinar sus decisiones. Estos trabajos muestran el interés por utilizar técnicas de inteligencia artificial y sistemas multiagente para atender problemas de tráfico que no pueden analizarse únicamente desde una sola intersección.

<h2>Descripción general de la solución</h2>
Simulamos una red de tráfico conformada por algunas de las intersecciones dentro del distrito tec en 3 tiempos del dia diferentes, representando volumenes de tráfico promedio variantes entre cada tiempo. Nuestro objetivo fue ver que tipo de agente semaforico podía permitir el mayor flujo de tráfico neto en la red de intersecciones en estos diversos escenarios. Simulamos 3 tipos de agentes semaforicos;
<br>- Tiempos fijos
<br>- Agente con heuristica
<br>- Agente con Q-learning implementado
<br>Todos los resultados pueden ser consultados en el reporte adjunto al final de este archivo.

<h2>Como correr la simulación?</h2>
- Clonar el repo de github al local.<br>
- Descargar todas las dependencias<br>
- Abrir la ruta en la que se encuentra el archivo "Simulación de transito websockets.py" en la terminal<br>
- descargar las dependencias<br>
<code>pip -q install "agentpy==0.1.5" "SALib==1.4.7" "matplotlib"
</code><br>
- Correr el archivo python "Simulación de transito websockets.py"<br>
- Correr el proyecto de Unity<br>
- Esperar a que la simulación termine de generarse, y dar enter al terminar en la terminal del archivo .py
<br><br>
<h2><a href="https://canva.link/59rlc70cfdarf7y">- Liga de la presentación al socio</a></h2><br><br>
<h2><a href="https://docs.google.com/document/d/1vKOQuDxgUCovolk5ylcRJXIvger4z5Adv_jR-GcrWXI/edit?usp=sharing">- Liga del reporte</a></h2><br><br>
