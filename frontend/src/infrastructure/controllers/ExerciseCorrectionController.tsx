import React, { useState, useEffect } from "react"
import type { CorrectionExerciseResponseType } from "../../domain/models/correction_exercise";
import ExerciseCorrectionView from '../views/ExerciseCorrectionView';
import type { ExerciseCorrectionModel } from "../models/ExerciseCorrectionModel";

interface ExerciseCorrectionProps {
    solution: string;
    corrections: CorrectionExerciseResponseType[];
    showExerciseCorrection: boolean;
    score?: number;
}

const ExerciseCorrection: React.FC<ExerciseCorrectionProps> = ({ showExerciseCorrection, corrections, score }) => {
    // Show corrections by default if there are corrections available
    const [showCorrection, setShowCorrection] = useState(() => {
        return !!(corrections && corrections.length > 0);
    });

    // Esto imprimirá en tu consola qué es lo que está recibiendo el botón
    useEffect(() => {
        console.log("🛠 Datos recibidos en el botón:", { 
            activado: showExerciseCorrection, 
            total: corrections?.length,
            contenido: corrections 
        });
    }, [corrections, showExerciseCorrection]);

    const switchShowCorrection = () => {
        console.log("🔘 Click en el botón. Estado anterior:", showCorrection);
        setShowCorrection(!showCorrection);
    }

    const model: ExerciseCorrectionModel = {
        // Forzamos la visibilidad si hay datos, por si el padre olvidó el flag
        showExerciseCorrection: showExerciseCorrection || (corrections && corrections.length > 0),
        showCorrection,
        corrections: corrections || [],
        switchShowCorrection,
        score
    };

    return <ExerciseCorrectionView model={model} />;
}

export default ExerciseCorrection