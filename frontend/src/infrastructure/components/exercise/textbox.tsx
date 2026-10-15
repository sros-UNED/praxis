import React, { useState } from 'react';
import { Input } from 'antd';
import TextArea from 'antd/es/input/TextArea';

interface ExerciseTextboxProps {
    index: number;
    readOnly: boolean;
    exercise: string;
    small: boolean;          // true = ejercicio de rellenar hueco (fillBlank)
    value?: string;
    onAnswer: (answer: string, index: number) => void;
}

/** Marcas de hueco que puede usar el modelo: ___ , ... , … , ( ) , [ ] */
const BLANK = /_{2,}|\.{3,}|…|\(\s*\)|\[\s*\]/;

const ExerciseTextbox: React.FC<ExerciseTextboxProps> = ({ index, readOnly, exercise, small, value = '', onAnswer }) => {
    const textLimit = 150;
    const [count, setCount] = useState(value.length);

    const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
        const text = e.target.value.substring(0, textLimit);
        setCount(text.length);
        onAnswer(text, index);
    };

    // Rellenar hueco: la caja de respuesta va dentro de la frase, en el lugar del hueco
    const blank = small ? exercise.match(BLANK) : null;
    if (blank && blank.index !== undefined) {
        const before = exercise.slice(0, blank.index);
        const after = exercise.slice(blank.index + blank[0].length);
        return (
            <div style={{ margin: '8px 0', lineHeight: 2.2 }}>
                {before}
                <Input
                    readOnly={readOnly}
                    value={value}
                    onChange={handleChange}
                    maxLength={40}
                    placeholder="?"
                    style={{ width: `${Math.max(8, (value.length || 0) + 3)}ch`, margin: '0 4px' }}
                />
                {after}
            </div>
        );
    }

    return (
        <>
            <div>{exercise}</div>
            <TextArea
                readOnly={readOnly}
                style={{ marginRight: '10pt', width: small ? '20%' : '100%' }}
                rows={1}
                value={value}
                onChange={handleChange}
            />
            <div> {count}/{textLimit}</div>
        </>
    );
}
export default ExerciseTextbox;
