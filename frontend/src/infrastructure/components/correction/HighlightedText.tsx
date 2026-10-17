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
 * Localiza cada error en el texto del alumno (en orden, sin solapes).
 * Los errores que no aparecen literalmente en el texto se ignoran aquí
 * (siguen apareciendo en la lista de errores de la corrección).
 */
const isLetter = (ch: string | undefined) => !!ch && /[\p{L}\p{N}']/u.test(ch);

/** Primera aparición de `needle` desde `from` como palabra completa (no dentro de otra palabra). */
const indexOfWord = (haystack: string, needle: string, from: number): number => {
    let i = haystack.indexOf(needle, from);
    while (i !== -1) {
        const before = haystack[i - 1];
        const after = haystack[i + needle.length];
        if (!isLetter(before) && !isLetter(after)) return i;
        i = haystack.indexOf(needle, i + 1);
    }
    return -1;
};

const findMatches = (text: string, errors: ErrorResponseType[]): Match[] => {
    const lower = text.toLowerCase();
    const matches: Match[] = [];
    const overlaps = (start: number, end: number) =>
        matches.some(m => start < m.end && end > m.start);

    let cursor = 0;
    for (const error of errors) {
        // El backend calcula la posición a partir del campo `before` del modelo.
        // Cuando viene, es fiable incluso si el mismo fragmento aparece varias
        // veces en el texto, que es justo donde fallaba la búsqueda por cadena.
        // start === end señala el hueco de una palabra que falta.
        if (typeof error.start === 'number' && typeof error.end === 'number') {
            if (!overlaps(error.start, error.end) || error.start === error.end) {
                matches.push({ start: error.start, end: error.end, error });
                cursor = error.end;
            }
            continue;
        }

        const needle = (error.error || '').trim().toLowerCase();
        if (!needle) continue;

        // 1º a partir del último error encontrado; 2º desde el principio del texto
        let start = indexOfWord(lower, needle, cursor);
        if (start === -1 || overlaps(start, start + needle.length)) {
            start = -1;
            let from = 0;
            while ((from = indexOfWord(lower, needle, from)) !== -1) {
                if (!overlaps(from, from + needle.length)) { start = from; break; }
                from += 1;
            }
        }
        if (start === -1) continue;

        matches.push({ start, end: start + needle.length, error });
        cursor = start + needle.length;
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
            // Una omisión no tiene texto que subrayar: se marca el hueco con un
            // cursor fino, para que el alumno vea DÓNDE le falta la palabra.
            parts.push(
                <Tooltip key={i} title={titulo}>
                    <span
                        style={{
                            color: info.color,
                            fontWeight: 700,
                            cursor: 'help',
                            padding: '0 1px',
                        }}
                        aria-label={`falta ${m.error.correction}`}
                    >
                        ‸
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
