export interface InputRedactionModel {
    showCorrection: boolean;
    showInputRedaction: boolean;
    content: string;
    textLimit: number;
    count: number;
    disableSubmit: boolean;
    onTextChange: (e: React.ChangeEvent<HTMLTextAreaElement>) => void;
    localevaluateText: () => void;
}