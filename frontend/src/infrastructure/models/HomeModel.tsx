import type { CorrectionResponseType } from "../../domain/models/correction_response";
import type { EvaluationResponseType } from "../../domain/models/evaluation_response";
import type { ExerciseType } from "../../domain/models/exercise";
import type { ExerciseCorrectionResponseType } from "../../domain/models/exercise_correction";
import type { PracticeState } from "./ExercisesModel";

/** Estado de la práctica tras corregir: permite salir si no hay ejercicios que hacer. */
export type PracticeStatus = 'none' | 'no_errors' | 'exercises_failed';

export interface HomeViewModel {
    showIntroduction: boolean;
    showCorrection: boolean;
    showFinalCorrection: boolean;
    showExercises: boolean;
    isCorrectionLoading: boolean;
    isExercisesLoading: boolean;
    isEvaluationLoading: boolean;
    showFinalEvaluation: boolean;
    showEvaluation: boolean;

    introduction: string[];
    correction: CorrectionResponseType | undefined;
    evaluation: EvaluationResponseType | undefined;
    exercisesCorrection: ExerciseCorrectionResponseType | undefined;

    items: ExerciseType[];
    correctedText: string;
    originalText: string;
    errorsCount?: { grammatical: number; orthographic: number; connectors: number };

    setItems: (items: ExerciseType[]) => void;
    evaluateText: (content: string, finalVersion?: boolean) => void;
    setFinalEvaluation: (content: ExerciseCorrectionResponseType | undefined) => void;
    startRewrite: () => void;
    attempt: number;
    attemptHistory: { score?: number; level?: string }[];
    practiceStatus: PracticeStatus;
    inputKey: number;
    startNewText: () => void;
    retryExercises: () => void;
    goToDashboard: () => void;
    saveProgress: (state: PracticeState, items: ExerciseType[]) => void;
    initialPractice?: PracticeState;
}