"""Punto de entrada: streamlit run app.py"""

# La condición es indispensable: en Windows cada proceso trabajador vuelve a importar este
# archivo (con otro __name__) y no debe dibujar la interfaz.
if __name__ == "__main__":
    from motorx7.interfaz.principal import main

    main()
