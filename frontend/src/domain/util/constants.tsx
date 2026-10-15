 
export const apiUrl = '/api/';
export const default_correction = 'correction';
export const exercises = 'exercises';
export const exerciseCorrection = 'exercise_correction';

export const introduction = 'introduction';
export const correction = 'correction';
export const content = 'content';
export const solution = 'solution';
export const exerciseSolution = 'exerciseSolution';
export const evaluation = 'evaluation';

export const urlIntroduction = `${apiUrl}${introduction}`;
export const urlCorrection = `${apiUrl}${correction}`;
export const urlContent = `${apiUrl}${content}`;
export const urlSolution = `${apiUrl}${solution}`;
export const urlExercises = `${apiUrl}${exercises}`;
export const urlExerciseSolution = `${apiUrl}${exerciseSolution}`;    
export const urlEvaluation = `${apiUrl}${evaluation}`;
export const urlExerciseCorrection = `${apiUrl}${exerciseCorrection}`;

export const max_exercises = 9;
/** Ejercicios por ronda de práctica (una llamada a /api/exercises). */
export const exercises_per_round = 3;
/** Rondas de práctica como máximo antes de pasar a reescribir la redacción. */
export const max_rounds = 3;
/** Porcentaje de aciertos para considerar superada una ronda. */
export const pass_threshold = 75;
export class connection_status {
    static OK = 'OK';
    static KO = 'KO';
}
export class exercise_types {
    static fillBlank = "fillBlank";
    static multiple = "multiple";
    static textFree = "textFree" ;
}
export class correction_status {
    static correct = "correct";
    static incorrect = "incorrect";
}

export class input_types {
    static input_redaction = "inputRedaction";
    static input_final_redaction = "inputFinalRedaction";
}