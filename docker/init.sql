-- Le compte applicatif peut migrer ses tables sans être superutilisateur.
\getenv app_password APP_DB_PASSWORD
CREATE ROLE smartmed_app LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE smartmed TO smartmed_app;
GRANT USAGE, CREATE ON SCHEMA public TO smartmed_app;
