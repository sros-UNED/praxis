import { Modal } from 'antd';

/**
 * Aviso al salir de la práctica cuando todavía no se ha guardado nada
 * (la sesión solo se guarda al terminar la primera ronda de 3 ejercicios).
 * La pantalla de práctica registra aquí una función que dice si hay trabajo sin guardar;
 * la cabecera llama a confirmLeave() antes de navegar o cerrar sesión.
 */
let guard: (() => boolean) | null = null;

export const setLeaveGuard = (fn: (() => boolean) | null) => {
    guard = fn;
};

export const hasUnsavedWork = (): boolean => !!guard && guard();

export const LEAVE_WARNING =
    'Si sales ahora no se guardará la sesión: se guarda cuando terminas los 3 primeros ejercicios. ¿Quieres seguir o salir?';

export const confirmLeave = (): Promise<boolean> => {
    if (!hasUnsavedWork()) return Promise.resolve(true);
    return new Promise((resolve) => {
        Modal.confirm({
            title: '¿Salir sin guardar?',
            content: LEAVE_WARNING,
            okText: 'Salir sin guardar',
            okButtonProps: { danger: true },
            cancelText: 'Seguir con los ejercicios',
            onOk: () => { setLeaveGuard(null); resolve(true); },
            onCancel: () => resolve(false),
        });
    });
};
