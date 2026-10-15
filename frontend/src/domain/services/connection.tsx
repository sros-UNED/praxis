import { useEffect, useState } from 'react';
import { connection_status } from '../util/constants';
import { getToken } from './auth';

/** Cabeceras con el token JWT: las rutas de IA del backend exigen usuario autenticado. */
const authHeaders = (): Record<string, string> => {
    const token = getToken();
    return {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
    };
};

/**
 * Normaliza la URL para que el navegador conecte con el servidor de Flask.
 * Usa rutas relativas para funcionar tanto en local como en producción.
 */
const getCleanUrl = (endpoint: string): string => {
    // Usar rutas relativas - funciona tanto en local (con proxy de Vite) como en producción (con Apache/Nginx)
    if (endpoint.startsWith('http')) {
        return endpoint;
    }
    return endpoint.startsWith('/') ? endpoint : '/' + endpoint;
};

/**
 * Extrae el JSON de la respuesta, ignorando texto conversacional previo o posterior.
 */
const safeJsonParse = (rawString: string) => {
    try {
        const firstBrace = rawString.indexOf('{');
        const lastBrace = rawString.lastIndexOf('}');

        if (firstBrace === -1 || lastBrace === -1) {
            return { answer: rawString };
        }

        const jsonString = rawString.substring(firstBrace, lastBrace + 1);
        return JSON.parse(jsonString);
    } catch (e) {
        console.error("❌ Error al procesar respuesta del servidor:", rawString);
        return { answer: rawString };
    }
};

export const fetchData = async (endpoint: string, question: string): Promise<any> => {
    const finalUrl = getCleanUrl(endpoint);
    try {
        const response = await fetch(finalUrl, {
            method: "POST",
            headers: authHeaders(),
            body: JSON.stringify({ user_prompt: question }),
        });

        if (!response.ok) {
            return { status: connection_status.KO, error: `HTTP ${response.status}` };
        }
        const data = await response.json();
        const parsedData = safeJsonParse(data.answer || "");
        return { status: connection_status.OK, data: parsedData };
    } catch (error) {
        return { status: connection_status.KO, error };
    }
};

export const useFetch = (endpoint: string, question: string): any => {
    const [data, setData] = useState<any>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(false);
    const controller = new AbortController();

    const getData = async () => {
        if (!question && endpoint.includes('correction')) return;
        setLoading(true);
        setError(false);

        try {
            const response = await fetch(getCleanUrl(endpoint), {
                method: "POST",
                headers: authHeaders(),
                signal: controller.signal,
                body: JSON.stringify({ user_prompt: question }),
            });

            if (!response.ok) {
                setError(true);
                return;
            }
            const dataResponse = await response.json();
            const parsedData = safeJsonParse(dataResponse.answer || "");

            setData({ status: connection_status.OK, data: parsedData });
        } catch (err: any) {
            if (err.name !== 'AbortError') setError(true);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        getData();
        return () => controller.abort();
    }, [question, endpoint]);

    return { data, loading, error };
};