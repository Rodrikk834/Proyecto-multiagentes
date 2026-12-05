using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using UnityEngine;

public class SimulacionWebSocket : MonoBehaviour
{
    [Range(1, 3)]
    public int prueba = 1;
    public int puerto = 8765;
    public float escala = 1f;
    public float intervaloPaso = 0.2f;
    public float velocidadRotacion = 12f;
    public GameObject prefabCarro;
    public GameObject prefabSemaforo;

    private static TcpListener servidor;
    private static Thread hiloServidor;
    private static bool activo;
    private static int instancias;
    private static int versionGlobal;
    private static readonly object candado = new object();
    private static readonly Dictionary<int, PruebaData> ultimosDatos = new Dictionary<int, PruebaData>();

    private int ultimaVersion = -1;
    private float tiempoDesdePaquete;
    private readonly Dictionary<int, EstadoCarro> carros = new Dictionary<int, EstadoCarro>();
    private readonly Dictionary<int, Renderer> semaforos = new Dictionary<int, Renderer>();
    private readonly HashSet<int> activosPaso = new HashSet<int>();

    private class EstadoCarro
    {
        public GameObject obj;
        public Vector3 inicio;
        public Vector3 destino;
        public Quaternion rotacionDestino;
        public bool tieneRotacion;
    }

    private void Awake()
    {
        lock (candado)
        {
            instancias++;
            if (servidor == null)
            {
                IniciarServidor(puerto);
            }
        }
    }

    private void Update()
    {
        PruebaData datos = null;

        lock (candado)
        {
            if (versionGlobal != ultimaVersion && ultimosDatos.ContainsKey(prueba))
            {
                datos = ultimosDatos[prueba];
                ultimaVersion = versionGlobal;
            }
        }

        if (datos != null)
        {
            tiempoDesdePaquete = 0f;
            ActualizarCarros(datos.carros);
            ActualizarSemaforos(datos.semaforos);
        }

        InterpolarCarros();
    }

    private void InterpolarCarros()
    {
        tiempoDesdePaquete += Time.deltaTime;
        float t = intervaloPaso > 0f ? Mathf.Clamp01(tiempoDesdePaquete / intervaloPaso) : 1f;

        foreach (EstadoCarro estado in carros.Values)
        {
            if (!estado.obj.activeSelf) continue;

            estado.obj.transform.localPosition = Vector3.Lerp(estado.inicio, estado.destino, t);

            if (estado.tieneRotacion)
            {
                estado.obj.transform.localRotation = Quaternion.Slerp(
                    estado.obj.transform.localRotation,
                    estado.rotacionDestino,
                    Time.deltaTime * velocidadRotacion
                );
            }
        }
    }

    private void ActualizarCarros(CarroData[] lista)
    {
        if (prefabCarro == null || lista == null) return;

        activosPaso.Clear();

        foreach (CarroData c in lista)
        {
            activosPaso.Add(c.id);
            Vector3 nuevaPos = new Vector3((c.x - 837f) * escala, 0f, -(c.y - 750f) * escala);

            if (!carros.TryGetValue(c.id, out EstadoCarro estado))
            {
                GameObject obj = Instantiate(prefabCarro, transform);
                obj.name = "Carro_" + c.id;
                obj.transform.localPosition = nuevaPos;

                estado = new EstadoCarro
                {
                    obj = obj,
                    inicio = nuevaPos,
                    destino = nuevaPos,
                    rotacionDestino = obj.transform.localRotation,
                    tieneRotacion = false
                };
                carros[c.id] = estado;
            }
            else if (!estado.obj.activeSelf)
            {
                estado.obj.SetActive(true);
                estado.obj.transform.localPosition = nuevaPos;
                estado.inicio = nuevaPos;
                estado.destino = nuevaPos;
                estado.tieneRotacion = false;
            }
            else
            {
                Vector3 direccion = nuevaPos - estado.destino;
                if (direccion.sqrMagnitude > 0.0001f)
                {
                    Quaternion rot = Quaternion.LookRotation(direccion, Vector3.up);
                    if (!estado.tieneRotacion)
                    {
                        estado.obj.transform.localRotation = rot;
                        estado.tieneRotacion = true;
                    }
                    estado.rotacionDestino = rot;
                }

                estado.inicio = estado.obj.transform.localPosition;
                estado.destino = nuevaPos;
            }
        }

        foreach (var par in carros)
        {
            if (!activosPaso.Contains(par.Key))
            {
                par.Value.obj.SetActive(false);
            }
        }
    }

    private void ActualizarSemaforos(SemaforoData[] lista)
    {
        if (prefabSemaforo == null || lista == null) return;

        for (int i = 0; i < lista.Length; i++)
        {
            SemaforoData s = lista[i];

            if (!semaforos.TryGetValue(i, out Renderer rend))
            {
                GameObject obj = Instantiate(prefabSemaforo, transform);
                obj.name = s.cruce + "_" + s.via;
                obj.transform.localPosition = new Vector3((s.x - 837f) * escala, 0f, -(s.y - 750f) * escala);
                rend = obj.GetComponentInChildren<Renderer>();
                semaforos[i] = rend;
            }

            if (rend != null)
            {
                Color color = s.estado == "verde" ? Color.green : (s.estado == "amarillo" ? Color.yellow : Color.red);
                rend.material.color = color;
                if (rend.material.HasProperty("_BaseColor"))
                {
                    rend.material.SetColor("_BaseColor", color);
                }
            }
        }
    }

    private static void IniciarServidor(int port)
    {
        activo = true;
        servidor = TcpListener.Create(port);
        servidor.Start();
        hiloServidor = new Thread(BucleServidor) { IsBackground = true };
        hiloServidor.Start();
    }

    private static void BucleServidor()
    {
        while (activo)
        {
            try
            {
                using (TcpClient cliente = servidor.AcceptTcpClient())
                using (NetworkStream stream = cliente.GetStream())
                {
                    if (!RealizarHandshake(stream)) continue;
                    LeerMensajes(stream);
                }
            }
            catch
            {
                if (!activo) break;
            }
        }
    }

    private static bool RealizarHandshake(NetworkStream stream)
    {
        StringBuilder sb = new StringBuilder();
        byte[] b = new byte[1];

        while (activo)
        {
            int n = stream.Read(b, 0, 1);
            if (n <= 0) return false;
            sb.Append((char)b[0]);
            if (sb.Length >= 4 && sb.ToString(sb.Length - 4, 4) == "\r\n\r\n") break;
        }

        string clave = "";
        foreach (string linea in sb.ToString().Split('\n'))
        {
            if (linea.StartsWith("Sec-WebSocket-Key:", StringComparison.OrdinalIgnoreCase))
            {
                clave = linea.Substring(18).Trim();
                break;
            }
        }

        if (string.IsNullOrEmpty(clave)) return false;

        string accept = Convert.ToBase64String(
            SHA1.Create().ComputeHash(
                Encoding.UTF8.GetBytes(clave + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11")
            )
        );

        string respuesta =
            "HTTP/1.1 101 Switching Protocols\r\n" +
            "Connection: Upgrade\r\n" +
            "Upgrade: websocket\r\n" +
            "Sec-WebSocket-Accept: " + accept + "\r\n\r\n";

        byte[] datos = Encoding.UTF8.GetBytes(respuesta);
        stream.Write(datos, 0, datos.Length);
        return true;
    }

    private static void LeerMensajes(NetworkStream stream)
    {
        MemoryStream acumulador = new MemoryStream();
        byte[] cabecera = new byte[2];

        while (activo)
        {
            if (!LeerExacto(stream, cabecera, 2)) break;

            bool fin = (cabecera[0] & 0x80) != 0;
            int opcode = cabecera[0] & 0x0F;
            bool enmascarado = (cabecera[1] & 0x80) != 0;
            long longitud = cabecera[1] & 0x7F;

            if (longitud == 126)
            {
                byte[] ext = new byte[2];
                if (!LeerExacto(stream, ext, 2)) break;
                longitud = (ext[0] << 8) | ext[1];
            }
            else if (longitud == 127)
            {
                byte[] ext = new byte[8];
                if (!LeerExacto(stream, ext, 8)) break;
                longitud = 0;
                for (int i = 0; i < 8; i++) longitud = (longitud << 8) | ext[i];
            }

            byte[] mascara = new byte[4];
            if (enmascarado && !LeerExacto(stream, mascara, 4)) break;

            byte[] payload = new byte[longitud];
            if (longitud > 0 && !LeerExacto(stream, payload, (int)longitud)) break;

            if (enmascarado)
            {
                for (int i = 0; i < payload.Length; i++)
                {
                    payload[i] ^= mascara[i % 4];
                }
            }

            if (opcode == 8) break;

            if (opcode == 9)
            {
                byte[] pong = new byte[2 + payload.Length];
                pong[0] = 0x8A;
                pong[1] = (byte)payload.Length;
                Buffer.BlockCopy(payload, 0, pong, 2, payload.Length);
                stream.Write(pong, 0, pong.Length);
                continue;
            }

            if (opcode == 1 || opcode == 0)
            {
                acumulador.Write(payload, 0, payload.Length);
                if (fin)
                {
                    string json = Encoding.UTF8.GetString(acumulador.ToArray());
                    acumulador.SetLength(0);
                    ProcesarJson(json);
                }
            }
        }
    }

    private static bool LeerExacto(NetworkStream stream, byte[] buffer, int cantidad)
    {
        int leidos = 0;
        while (leidos < cantidad)
        {
            int n = stream.Read(buffer, leidos, cantidad - leidos);
            if (n <= 0) return false;
            leidos += n;
        }
        return true;
    }

    private static void ProcesarJson(string json)
    {
        PaqueteWrapper paquete = JsonUtility.FromJson<PaqueteWrapper>("{\"pruebas\":" + json + "}");
        if (paquete == null || paquete.pruebas == null) return;

        lock (candado)
        {
            foreach (PruebaData p in paquete.pruebas)
            {
                ultimosDatos[p.prueba] = p;
            }
            versionGlobal++;
        }
    }

    private void OnDestroy()
    {
        lock (candado)
        {
            instancias--;
            if (instancias <= 0) DetenerServidor();
        }
    }

    private void OnApplicationQuit()
    {
        DetenerServidor();
    }

    private static void DetenerServidor()
    {
        activo = false;
        if (servidor != null)
        {
            servidor.Stop();
            servidor = null;
        }
    }
}

[Serializable]
public class CarroData
{
    public int id;
    public float x;
    public float y;
    public string estado;
}

[Serializable]
public class SemaforoData
{
    public string cruce;
    public string via;
    public float x;
    public float y;
    public string estado;
}

[Serializable]
public class PruebaData
{
    public int prueba;
    public int paso;
    public CarroData[] carros;
    public SemaforoData[] semaforos;
}

[Serializable]
public class PaqueteWrapper
{
    public PruebaData[] pruebas;
}