import { Layout, Button } from "antd"
import React from "react"
import { correction_status } from "../../domain/util/constants"
import type { ExerciseCorrectionModel } from "../models/ExerciseCorrectionModel";

interface ExerciseCorrectionViewProps {
    model: ExerciseCorrectionModel;
}

const ExerciseCorrectionView: React.FC<ExerciseCorrectionViewProps> = ({ model }) => {
    return (<>
        {/* Eliminamos model.showExerciseCorrection de aquí para que el botón sea el que mande */}
        {model.showCorrection && (
            <div style={{ padding: '10px', backgroundColor: '#f0f2f5', marginBottom: '10px' }}>
                <Layout.Header style={{ background: 'transparent', padding: 0, height: 'auto', lineHeight: '1.5' }}>
                    <strong>Exercises Correction</strong>
                </Layout.Header>
                {/* Score Display */}
                {model.score !== undefined && (
                    <div style={{ 
                        margin: '10px 0', 
                        padding: '10px', 
                        backgroundColor: model.score >= 75 ? '#d9f7be' : '#fff1b8',
                        borderRadius: '4px',
                        fontWeight: 'bold'
                    }}>
                        Score: {model.score}% 
                        {model.score >= 75 ? ' - Great job!' : ' - Keep practicing!'}
                    </div>
                )}
                 {model.corrections.length > 0 ? (
                     model.corrections.map((correction, index) => (
                         <div key={index} style={{ margin: '5px 0' }}>
                             {index + 1}) - {correction.correction} - 
                             <b style={{ color: correction.definitive_correction === correction_status.correct ? "green" : "red" }}>
                                 {correction.definitive_correction === correction_status.correct ? " Ok" : " Error"}
                             </b>
                             {/* Mini-explicación cuando es incorrecto */}
                             {correction.definitive_correction === correction_status.incorrect && (
                                 <div style={{
                                     marginTop: '4px',
                                     padding: '4px 8px',
                                     backgroundColor: '#fff2e8',
                                     borderLeft: '3px solid #ffa940',
                                     fontSize: '13px',
                                     color: '#8c5319'
                                 }}>
                                     💡 {correction.feedback || 'Revisa tu respuesta: puede haber errores de ortografía, gramática o vocabulario. Asegúrate de que la oración tenga sentido completo.'}
                                 </div>
                             )}
                         </div>
                     ))
                 ) : (
                    <p>No hay correcciones que mostrar (posible error de formato en la IA).</p>
                )}
            </div>
        )}
        <div>
            <Button type="primary" onClick={model.switchShowCorrection}>
                {model.showCorrection ? 'Hide Correction' : 'Show Correction'}
            </Button>
        </div>
    </>)
}

export default ExerciseCorrectionView