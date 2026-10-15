import type { CorrectionExerciseResponseType } from "../../domain/models/correction_exercise";
import type { ExerciseType } from "../../domain/models/exercise";
import type { QuestionGroupType } from "../../domain/models/question_group";

/**
 * Fases de la práctica:
 *  answering  -> el alumno resuelve los ejercicios de la ronda, uno a uno
 *  loading    -> se piden ejercicios nuevos al modelo
 *  correcting -> se corrige la ronda
 *  decision   -> se muestra el resultado y el alumno elige qué hacer
 *  rewrite    -> el alumno ha pasado a reescribir su redacción
 *  finished   -> el alumno ha terminado por hoy
 */
export type PracticePhase = 'answering' | 'loading' | 'correcting' | 'decision' | 'rewrite' | 'finished';

/** Estado de la práctica que se guarda en la sesión para poder retomarla donde se dejó */
export interface PracticeState {
    phase: PracticePhase;
    round: number;
    roundStart: number;
    visibleCount: number;
    roundScore?: number;
    roundCorrections: CorrectionExerciseResponseType[];
    allCorrections: CorrectionExerciseResponseType[];
}

export interface ExercisesModel {
    visibleItems: ExerciseType[];
    isReadOnly: (item: ExerciseType) => boolean;
    phase: PracticePhase;
    currentExerciseNumber: number;   // ejercicio actual dentro de la ronda (1..3)
    exercisesInRound: number;
    round: number;                   // ronda actual (1..max_rounds)
    maxRounds: number;
    isLastInRound: boolean;
    canContinue: () => boolean;
    setSolved: (answers: QuestionGroupType) => void;
    next: () => void;
    roundScore?: number;
    passed: boolean;
    passThreshold: number;
    canPracticeMore: boolean;
    roundCorrections: CorrectionExerciseResponseType[];
    allCorrections: CorrectionExerciseResponseType[];
    practiceMore: () => void;
    rewrite: () => void;
    finish: () => void;
    goToDashboard: () => void;
    firstRoundPending: boolean;      // aún no se ha corregido la 1.ª ronda: salir no guarda nada
    leaveWarning: string;
}
