"""Diagnósticos públicos acotados: nunca rutas, stderr ni texto del expediente."""
MESSAGES={
    'MOTOR_NO_ENCONTRADO':'No se encuentra el motor OCR configurado. Revisa su carpeta y el manifiesto local.',
    'MOTOR_ALTERADO':'El motor OCR no coincide con su manifiesto. Revisa el runtime validado.',
    'MOTOR_NO_VALIDADO':'El motor OCR no tiene un manifiesto compatible y validado.',
    'CONFIGURACION_INVALIDA':'La configuración OCR no es válida. Revisa la activación y el modo de lectura.',
    'OCR_NO_DISPONIBLE':'No se pudo iniciar el OCR. Revisa la activación local y el runtime.',
    'OCR_NO_HABILITADO':'El OCR no está habilitado en este espacio de trabajo.',
}


def unavailable(code):
    code=code if code in MESSAGES else 'OCR_NO_HABILITADO' if code is None else 'OCR_NO_DISPONIBLE'
    return code,MESSAGES[code]+' La codificación manual sigue disponible.'
