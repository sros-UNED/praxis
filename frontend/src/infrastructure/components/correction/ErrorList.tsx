import React from 'react';
import { List, Tag, Typography } from 'antd';
import type { ErrorResponseType } from '../../../domain/models/error_response';
import { getErrorTypeInfo } from './errorTypes';

const { Text } = Typography;

/** Lista de errores de la corrección: tipo, error → corrección y explicación. */
const ErrorList: React.FC<{ errors?: ErrorResponseType[] }> = ({ errors }) => {
    if (!errors || errors.length === 0) {
        return <Text type="success">No se han encontrado errores. ¡Buen trabajo!</Text>;
    }
    return (
        <List
            size="small"
            dataSource={errors}
            renderItem={(e) => {
                const info = getErrorTypeInfo(e.type);
                return (
                    <List.Item>
                        <div>
                            <Tag color={info.tag}>{info.label}</Tag>
                            {/* Si no hay fragmento erróneo es que falta una palabra:
                                tachar una cadena vacía dejaría una flecha huérfana. */}
                            {e.error ? (
                                <>
                                    <Text delete type="danger">{e.error}</Text>
                                    {' → '}
                                    <Text strong>{e.correction}</Text>
                                </>
                            ) : e.correction ? (
                                <>
                                    <Text type="secondary">falta </Text>
                                    <Text strong>{e.correction}</Text>
                                </>
                            ) : (
                                <Text type="secondary">sobra texto</Text>
                            )}
                            {e.description && (
                                <div style={{ marginTop: 4 }}>
                                    <Text type="secondary">{e.description}</Text>
                                </div>
                            )}
                        </div>
                    </List.Item>
                );
            }}
        />
    );
};

export default ErrorList;
