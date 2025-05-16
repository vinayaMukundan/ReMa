# Instructions to Set Up the Required Items on a Local Machine

Follow these OS-agnostic instructions for Windows or Mac to set up the required tools and configurations.

## 1. Install pgAdmin 4
### Steps:
1. **Download pgAdmin 4:**  
   - Visit the [pgAdmin official download page](https://www.pgadmin.org/download/) and select the appropriate installer for your operating system (Windows or Mac).
2. **Install pgAdmin 4:**  
   - Run the downloaded installer and follow the on-screen instructions.
   - For Windows, ensure you have PostgreSQL installed beforehand.
   - For Mac, drag the pgAdmin app to your Applications folder.
3. **Launch pgAdmin 4:**  
   - Open pgAdmin from your Start Menu (Windows) or Applications folder (Mac).
   - Configure the initial setup by creating a master password.

---

## 2. Install Docker Desktop
### Steps:
1. **Download Docker Desktop:**  
   - Visit [Docker Desktop's official site](https://docs.docker.com/get-docker/) and download the installer for Windows or Mac.
2. **Install Docker Desktop:**  
   - Run the installer:
     - For Windows, ensure Hyper-V and WSL 2 features are enabled during installation.
     - For Mac, follow the standard installation process via drag-and-drop.
   - Restart your machine if prompted.
3. **Verify Installation:**  
   - Open Docker Desktop and ensure it starts successfully.
   - Run `docker --version` in a terminal to confirm Docker is installed.

---

## 3. Set Up pgVector Using Docker
### Steps:
1. **Start the Database Container:**  
   Run the following commands in a terminal:
   ```sh
   docker pull ankane/pgvector
   docker run -d --name pgvector-container -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=admin -e POSTGRES_DB=RM_RUN -p 5433:5432 ankane/pgvector
   ```
2. **Verify the Setup:**  
   - Use `docker ps` to confirm that the container is running.
   - You can connect to this database using pgAdmin by registering a new server with the following credentials:
     - **Host:** localhost
     - **Port:** 5433
     - **Username:** postgres
     - **Password:** admin

---

## 4. Execute Table Setup Scripts
### Steps:
1. **Clone the Repository with SQL Scripts:**  
   ```sh
   git clone https://github.com/Vinayak-biju/ResearchMap.git
   cd ResearchMap/logic/SQL
   ```
2. **Using pgAdmin:**  
   - Connect to your database (`RM_RUN`) in pgAdmin.
   - Use the Query Tool to load and execute scripts from the repository.
   ```sql
   CREATE EXTENSION vector;
   ```

---

## 5. Set up Python IDE
### Steps:
1. **Set up a virtual environment** (if not already set up).
2. **Install required dependencies:**  
   ```sh
   pip install -r requirements.txt
   ```
3. **Run necessary Python scripts:**  
   ```sh
   py utils/DataDownload.py
   py main.py
   py utils/app.py
   ```

---

## 6. Vue.js Setup
### Steps:
1. **Navigate to the frontend directory:**  
   ```sh
   cd front\end/
   ```
2. **Install npm modules:**  
   ```sh
   npm install
   ```
3. **Run the Vue.js project locally:**  
   ```sh
   npm run serve
   ```

The recommended IDE for this setup is **Visual Studio Code**.

These steps will set up all required components on your local machine, ensuring compatibility across Windows and Mac systems.

