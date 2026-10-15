/** Colores y etiquetas de los tipos de error que devuelve la corrección. */
export const errorTypeInfo: Record<string, { label: string; color: string; tag: string }> = {
    grammatical: { label: 'Gramática', color: '#cf1322', tag: 'red' },
    orthographic: { label: 'Ortografía', color: '#d46b08', tag: 'orange' },
    connectors: { label: 'Conectores', color: '#1d39c4', tag: 'geekblue' },
};

export const getErrorTypeInfo = (type?: string) =>
    errorTypeInfo[(type || '').toLowerCase()] ?? { label: type || 'Error', color: '#531dab', tag: 'purple' };
