import sqlite3

def reparar():
    conn = sqlite3.connect('db.sqlite3')
    cursor = conn.cursor()
    
    # Lista de columnas nuevas para el ADN del Proyecto
    columnas = [
        ("fecha_inicio", "DATE"),
        ("fecha_fin", "DATE"),
        ("lunes", "BOOLEAN DEFAULT 1"),
        ("martes", "BOOLEAN DEFAULT 1"),
        ("miercoles", "BOOLEAN DEFAULT 1"),
        ("jueves", "BOOLEAN DEFAULT 1"),
        ("viernes", "BOOLEAN DEFAULT 1"),
        ("manana_activo", "BOOLEAN DEFAULT 1"),
        ("manana_inicio", "TIME"),
        ("manana_fin", "TIME"),
        ("tarde_activo", "BOOLEAN DEFAULT 1"),
        ("tarde_inicio", "TIME"),
        ("tarde_fin", "TIME")
    ]
    
    print("Iniciando cirugía de base de datos...")
    
    for nombre, tipo in columnas:
        try:
            cursor.execute(f"ALTER TABLE planning_proyecto ADD COLUMN {nombre} {tipo}")
            print(f"✅ Columna '{nombre}' añadida con éxito.")
        except sqlite3.OperationalError:
            print(f"ℹ️ La columna '{nombre}' ya existía, saltando...")
            
    conn.commit()
    conn.close()
    print("\n¡Cirugía completada! Ahora intenta ejecutar el servidor de nuevo.")

if __name__ == "__main__":
    reparar()