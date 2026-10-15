import React from 'react';
import { Button, Card, Tag, Tooltip, Statistic } from 'antd';
import type { CorrectionModel } from '../models/CorrectionModel';
import ErrorList from '../components/correction/ErrorList';

interface CorrectionViewProps {
    model: CorrectionModel
}

const CorrectionView: React.FC<CorrectionViewProps> = ({ model }) => {
    const level = model.correction?.level;
    const levelExplanation = model.correction?.level_explanation;

    return (
        <div style={{ marginTop: '20px' }}>
            {model.showCorrection && (
                <Card title="Teacher's Correction" style={{ marginBottom: '10px' }}>
                    <div 
                        style={{ fontSize: '16px', lineHeight: '1.8' }}
                        dangerouslySetInnerHTML={{ __html: model.correction?.answer || '' }} 
                    />
                    
                    <div style={{ marginTop: '15px' }}>
                        <Button type="primary" onClick={model.switchShowSolution}>
                            {model.showSolution
                                ? 'Ocultar errores y explicación'
                                : `Ver errores y explicación (${model.correction?.errors?.length ?? 0})`}
                        </Button>
                    </div>
                </Card>
            )}

            {model.showSolution && (
                <Card type="inner" title="Errores y explicación" style={{ marginTop: '10px', backgroundColor: '#fafafa' }}>
                    <ErrorList errors={model.correction?.errors} />
                </Card>
            )}

            {model.correction?.score !== undefined && (
                <Card type="inner" title="Nota de la redacción" style={{ marginTop: '10px' }}>
                    <Tooltip title={`Se calcula con los errores encontrados: ${model.correction.error_count ?? 0} errores en ${model.correction.word_count ?? 0} palabras = ${model.correction.errors_per_100_words ?? 0} errores por cada 100 palabras. Nota = 10 − (errores por cada 100 palabras ÷ 2).`}>
                        <span style={{ cursor: 'help' }}>
                            <Statistic value={model.correction.score} precision={1} suffix="/ 10" />
                        </span>
                    </Tooltip>
                    <div style={{ color: '#8c8c8c', fontSize: 12 }}>
                        {model.correction.error_count ?? 0} errores en {model.correction.word_count ?? 0} palabras. Pasa el ratón por la nota para ver cómo se calcula.
                    </div>
                </Card>
            )}

            {level && (
                <Card type="inner" title="English Level" style={{ marginTop: '10px', backgroundColor: '#f0f5ff' }}>
                    <div style={{ textAlign: 'center', padding: '10px' }}>
                        <Tag color="blue" style={{ fontSize: '24px', padding: '10px 20px' }}>
                            {level}
                        </Tag>
                        {levelExplanation && (
                            <p style={{ marginTop: '10px', fontSize: '16px' }}>
                                {levelExplanation}
                            </p>
                        )}
                    </div>
                </Card>
            )}
        </div>
    );
}

export default CorrectionView;