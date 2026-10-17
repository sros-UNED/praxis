export type ErrorResponseType = {
    /** Fragmento erróneo del texto del alumno. Cadena vacía cuando falta una palabra. */
    error: string,
    type: string,
    /** Reemplazo de `error`, la palabra que falta, o cadena vacía si sobra una palabra. */
    correction: string,
    description: string,
    /**
     * Palabras del alumno inmediatamente anteriores al error, copiadas literalmente.
     * El modelo no sabe contar caracteres, así que señala el sitio citando lo que
     * hay antes y el backend calcula la posición.
     */
    before?: string,
    /** Posición calculada en el backend. `null` si no se ha podido localizar. */
    start?: number | null,
    end?: number | null
}
