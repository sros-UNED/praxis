import React from 'react';
import { Tooltip } from 'antd';
import type { ErrorResponseType } from '../../../domain/models/error_response';
import { getErrorTypeInfo } from './errorTypes';

interface HighlightedTextProps {
    text: string;
    errors?: ErrorResponseType[];
}

type Match = { start: number; end: number; error: ErrorResponseType };

/**
 * Localiza cada error en el texto del alumno, sin solapes.
 *
 * Dos reglas, y las dos vienen de haber contado qué pasaba de verdad sobre 526
 * redacciones corregidas:
 *
 *  - Un tramo solo vale si no parte una palabra. Sin esto, un fragmento corto
 *    cae en la primera coincidencia que haya, que casi siempre está dentro de
 *    otra palabra: la «a» de «had», el «it» de «writing». El servidor ya aplica
 *    la misma regla al calcular la posición; aquí se vuelve a comprobar porque
 *    marcar la letra equivocada le enseña algo falso a un alumno que no tiene
 *    criterio para rebatirlo.
 *
 *  - Cuando dos errores caen sobre el mismo tramo gana EL MÁS CORTO, que es el
 *    más preciso. Antes ganaba el primero de la lista, de modo que un error de
 *    una palabra desaparecía del texto si el modelo había declarado además el
 *    tramo largo que lo contiene («had one → have a» tapaba a «had → have»).
 *
 * Lo que no se puede situar sigue apareciendo en la lista de errores: la lista
 * muestra siempre todo, el subrayado solo lo que sabe dónde va.
 */
const isLetter = (ch: string | undefined) => !!ch && /[\p{L}\p{N}']/u.test(ch);

/** True si [start, start+len) no parte una palabra por ninguno de sus dos lados. */
const onWordBoundary = (text: string, start: number, fragment: string): boolean => {
    if (!fragment) return true;
    const end = start + fragment.length;
    // Solo se exige frontera del lado en que el fragmento empieza o acaba en
    // carácter de palabra: uno que empiece por coma puede ir pegado al anterior.
    if (isLetter(fragment[0]) && isLetter(text[start - 1])) return false;
    if (isLetter(fragment[fragment.length - 1]) && isLetter(text[end])) return false;
    return true;
};

/** Primera aparición de `needle` desde `from` como palabra completa (no dentro de otra palabra). */
const indexOfWord = (haystack: string, needle: string, from: number): number => {
    let i = haystack.indexOf(needle, from);
    while (i !== -1) {
        if (onWordBoundary(haystack, i, needle)) return i;
        i = haystack.indexOf(needle, i + 1);
    }
    return -1;
};

const findMatches = (text: string, errors: ErrorResponseType[]): Match[] => {
    const lower = text.toLowerCase();
    const candidates: Match[] = [];
    // Desde dónde seguir buscando cada fragmento. Sin esto, un error que el
    // alumno comete dos veces se situaría las dos en la misma aparición y una
    // de ellas se perdería. Solo hace falta cuando el servidor no mandó
    // posición: cuando la manda, cada aparición trae la suya.
    const nextFrom = new Map<string, number>();

    for (const error of errors) {
        // El servidor calcula la posición a partir del campo `before` del modelo.
        // Cuando viene, es fiable incluso si el mismo fragmento aparece varias
        // veces en el texto. start === end señala el hueco de una palabra que falta.
        if (typeof error.start === 'number' && typeof error.end === 'number') {
            const fragment = text.slice(error.start, error.end);
            if (error.start === error.end || onWordBoundary(text, error.start, fragment)) {
                candidates.push({ start: error.start, end: error.end, error });
            }
            continue;
        }

        const needle = (error.error || '').trim().toLowerCase();
        if (!needle) continue;
        let start = indexOfWord(lower, needle, nextFrom.get(needle) ?? 0);
        if (start === -1) start = indexOfWord(lower, needle, 0);
        if (start === -1) continue;
        nextFrom.set(needle, start + Math.max(needle.length, 1));
        candidates.push({ start, end: start + needle.length, error });
    }

    // Los conflictos se resuelven por longitud, no por orden de llegada: entra
    // primero el tramo más corto y descarta a los que lo engloban. Las omisiones
    // (longitud cero) no tapan nada, así que entran siempre.
    const matches: Match[] = [];
    const overlaps = (start: number, end: number) =>
        matches.some(m => m.end > m.start && start < m.end && end > m.start);

    for (const c of [...candidates].sort((a, b) => (a.end - a.start) - (b.end - b.start))) {
        if (c.end === c.start || !overlaps(c.start, c.end)) matches.push(c);
    }
    return matches.sort((a, b) => a.start - b.start);
};

/** Muestra el texto del alumno con sus errores subrayados; al pasar el ratón se ve la corrección. */
const HighlightedText: React.FC<HighlightedTextProps> = ({ text, errors = [] }) => {
    const matches = findMatches(text, errors);
    const parts: React.ReactNode[] = [];
    let pos = 0;

    matches.forEach((m, i) => {
        if (m.start > pos) parts.push(text.slice(pos, m.start));
        const info = getErrorTypeInfo(m.error.type);
        const falta = m.end === m.start;           // no hay texto erróneo: falta algo
        const titulo = falta
            ? <span><b>{info.label}:</b> falta <b>{m.error.correction}</b>
                {m.error.description && <><br />{m.error.description}</>}</span>
            : <span><b>{info.label}:</b> {m.error.error} → <b>{m.error.correction}</b>
                {m.error.description && <><br />{m.error.description}</>}</span>;

        if (falta) {
            // Una omisión no tiene texto que subrayar: lo que hay que enseñar es
            // el HUECO. Antes se marcaba con un cursor fino del tamaño de la
            // letra, que pasaba desapercibido justo donde más falta hace verlo:
            // son el 6 % de los errores. Ahora es una cuña grande, en el color
            // del tipo de error y sobre un fondo tenue, para que se lea como una
            // marca puesta sobre el texto y no como un carácter más.
            parts.push(
                <Tooltip key={i} title={titulo}>
                    <span
                        style={{
                            color: info.color,
                            backgroundColor: `${info.color}1F`,
                            border: `1px solid ${info.color}`,
                            borderRadius: '3px',
                            fontSize: '1.15em',
                            fontWeight: 700,
                            lineHeight: 1,
                            cursor: 'help',
                            padding: '0 3px',
                            margin: '0 1px',
                            verticalAlign: 'baseline',
                        }}
                        aria-label={`falta ${m.error.correction}`}
                    >
                        ⌃
                    </span>
                </Tooltip>
            );
            pos = m.end;
            return;
        }

        parts.push(
            <Tooltip
                key={i}
                title={titulo}
            >
                <mark
                    style={{
                        backgroundColor: 'transparent',
                        color: info.color,
                        textDecoration: `underline wavy ${info.color}`,
                        textUnderlineOffset: '3px',
                        cursor: 'help',
                        padding: 0,
                    }}
                >
                    {text.slice(m.start, m.end)}
                </mark>
            </Tooltip>
        );
        pos = m.end;
    });
    if (pos < text.length) parts.push(text.slice(pos));

    return <span style={{ whiteSpace: 'pre-wrap' }}>{parts}</span>;
};

export default HighlightedText;
