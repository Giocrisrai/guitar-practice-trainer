//! La puerta para Python: cuatro funciones de C, sin enlaces generados.

use crate::{Ampli, SONIDOS};
use std::panic::{catch_unwind, AssertUnwindSafe};

/// La version de esta interfaz. `nucleo/motor.py` no usa una biblioteca de otra version.
#[no_mangle]
pub extern "C" fn motor_version() -> u32 {
    1
}

/// Crea un amplificador. Nulo si el sonido no existe o la frecuencia no tiene sentido.
#[no_mangle]
pub extern "C" fn motor_crear(sonido: u32, frecuencia_muestreo: f32) -> *mut Ampli {
    match SONIDOS.get(sonido as usize) {
        Some(ajustes) if (8_000.0..=192_000.0).contains(&frecuencia_muestreo) => {
            Box::into_raw(Box::new(Ampli::nuevo(*ajustes, frecuencia_muestreo)))
        }
        _ => std::ptr::null_mut(),
    }
}

/// Procesa `n` muestras en su sitio. Devuelve 0, o 1 si no se pudo (y deja silencio).
///
/// # Safety
/// `ampli` viene de `motor_crear` y sigue vivo; `datos` apunta a `n` muestras propias;
/// no hay dos llamadas a la vez con el mismo `ampli`.
#[no_mangle]
pub unsafe extern "C" fn motor_procesar(ampli: *mut Ampli, datos: *mut f32, n: usize) -> i32 {
    if ampli.is_null() || (datos.is_null() && n > 0) {
        return 1;
    }
    if n == 0 {
        return 0;
    }
    let bloque = std::slice::from_raw_parts_mut(datos, n);
    let ampli = &mut *ampli;
    match catch_unwind(AssertUnwindSafe(|| ampli.procesar(bloque))) {
        Ok(()) => 0,
        Err(_) => {
            bloque.fill(0.0);
            1
        }
    }
}

/// # Safety
/// `ampli` viene de `motor_crear` y no se vuelve a usar.
#[no_mangle]
pub unsafe extern "C" fn motor_destruir(ampli: *mut Ampli) {
    if !ampli.is_null() {
        drop(Box::from_raw(ampli));
    }
}
