# 📦 Guía Paso a Paso: Cómo publicar tu App en la Nube

Para que puedas abrir esta aplicación de investigación en cualquier **PC, Tablet (iPad/Android) o Teléfono** sin instalar nada, sigue estos pasos:

---

### Paso 1: Crear una cuenta en GitHub (Gratis)
1. Entra a [github.com](https://github.com/) y regístrate si aún no tienes cuenta.
2. Crea un **New Repository** (Nuevo Repositorio) público con el nombre: `investigacion-prensa`.

---

### Paso 2: Subir los archivos de la app
Sube los siguientes dos archivos (que ya tienes creados en tu proyecto) al repositorio de GitHub:
1. `app_investigacion.py` (El código de la aplicación).
2. `requirements.txt` (Las dependencias del sistema).

*Contenido del archivo `requirements.txt`:*
```text
streamlit
pandas
requests
beautifulsoup4
lxml
```

---

### Paso 3: Desplegar en Streamlit Cloud (Gratis)
1. Entra a [share.streamlit.io](https://share.streamlit.io/) y haz clic en **"Sign in with GitHub"**.
2. Haz clic en el botón **"New app"**.
3. Rellena los datos de tu repositorio:
   - **Repository:** `tu-usuario/investigacion-prensa`
   - **Branch:** `main` (o `master`)
   - **Main file path:** `app_investigacion.py`
4. Haz clic en **"Deploy!"**.

---

### ¡Listo!
Streamlit te asignará una dirección web única (por ejemplo: `https://investigacion-prensa.streamlit.app`). Podrás copiar ese enlace y abrirlo al instante en cualquier navegador web de tu tablet o computadora.
