import React, { useState } from "react"
import type { CorrectionResponseType } from "../../domain/models/correction_response";
import CorrectionView from "../views/CorrectionView";
import type { CorrectionModel } from "../models/CorrectionModel";

interface CorrectionProps {
    correction: CorrectionResponseType | undefined;
    showCorrection: boolean;
}

const Correction: React.FC<CorrectionProps> = ({ correction, showCorrection }) => {
    // El botón muestra u oculta la lista de errores con su explicación
    const [showSolution, setShowSolution] = useState(false);

    const model: CorrectionModel = {
        correction,
        showCorrection,
        showSolution,
        switchShowSolution: () => setShowSolution(!showSolution),
    };

    return <CorrectionView model={model} />;
}

export default Correction
