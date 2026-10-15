import { type  EvaluationBase } from './evaluation_base';
import { type ErrorResponseType } from './error_response';

export type CorrectionResponseType = EvaluationBase & { 
    original_text: string, 
    corrected_text: string, 
    answer: string, 
    errors: ErrorResponseType[],
    level?: string,
    level_explanation?: string,
    errors_count?: { grammatical: number; orthographic: number; connectors: number },
    // Nota calculada en el backend a partir de los errores (0-10)
    score?: number,
    word_count?: number,
    error_count?: number,
    errors_per_100_words?: number
}
