import "../../../pages/css/components.css";
import { Radio, type RadioChangeEvent } from 'antd';

interface ExerciseSelectProps {
    index: number;
    readOnly: boolean;
    exercise: string;
    value?: string;
    onAnswer: (value: string, index: number) => void;
    items: string[];
}

const ExerciseSelect: React.FC<ExerciseSelectProps> = ({ index, readOnly, exercise, value, onAnswer, items }) => {
    const handleChange = (e: RadioChangeEvent) => {
        onAnswer(e.target.value, index);
    };
    return (
        <>
            <div>{exercise}</div>
            <Radio.Group block disabled={readOnly} value={value} options={items.map(item => ({ label: item, value: item }))} onChange={handleChange} />
        </>
    );
}
export default ExerciseSelect;