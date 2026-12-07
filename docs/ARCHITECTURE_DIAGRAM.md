# Diagrammes d'architecture

## 1. Architecture globale

```mermaid
flowchart LR
  U[Demandeur, responsable, technicien] --> APP[Application et API à définir]
  APP --> PG[(PostgreSQL opérationnel)]
  PG --> DC[Debezium via Kafka Connect]
  DC --> K[(Kafka topics CDC)]
  K --> SS[Spark Structured Streaming]
  SS --> B[(Bronze Delta sur MinIO)]
  B --> S[(Silver Delta)]
  S --> G[(Gold Delta : KPI et features)]
  B -->|rejeu batch| SP[Spark batch / Spark SQL]
  SP --> S
  SP --> G
  A[Airflow] -. ordonnance .-> SP
  A -. orchestre .-> Q[Great Expectations : validations]
  G --> ML[Spark MLlib : candidat priorité]
  ML --> MF[MLflow : expériences et artefacts]
  MF -->|version approuvée| API[Service d'inférence à définir]
  APP -->|texte et attributs| API
  API -->|suggestion expliquée| APP
  APP -->|validation humaine| PG
  APP -->|requête RAG| RAG[Service RAG]
  DOC[Documentation approuvée] --> RAG
  G -->|résolutions autorisées| RAG
  RAG --> LLM[LLM local ou fournisseur validé]
  LLM --> RAG
  RAG -->|réponse avec sources| APP
  G --> SQL[Source SQL de serving à choisir]
  SQL --> SUP[Superset : tableaux métier]
  K -. métriques .-> OBS[Prometheus/exporters à choisir]
  SP -. métriques .-> OBS
  OBS --> GRAF[Grafana : monitoring technique]
  CAT[Catalogue et lignage à choisir] -. métadonnées .-> B
  CAT -. métadonnées .-> S
  CAT -. métadonnées .-> G
```

## 2. Circulation des données (Lambda + Medallion)

```mermaid
flowchart TB
  subgraph SOURCES[Sources]
    PG[(PostgreSQL : état opérationnel)]
    D[Documentation et résolutions autorisées]
  end
  subgraph INGESTION[Ingestion événementielle]
    C[Debezium / Kafka Connect]
    K[(Kafka : événements CDC)]
  end
  subgraph FAST[Chemin rapide / streaming]
    ST[Spark Structured Streaming]
    BR[(Bronze : brut + source + event time + ingest time)]
  end
  subgraph BATCH[Chemin batch / calcul de référence]
    AF[Airflow]
    SB[Spark batch + Spark SQL]
    GE[Great Expectations]
  end
  subgraph LAKE[Lakehouse Delta sur MinIO]
    SI[(Silver : normalisé, typé, dédupliqué, contrôlé)]
    GO[(Gold : agrégats, KPI, features)]
  end
  subgraph INTELLIGENCE[Usages intelligents]
    M[MLlib priorité + MLflow]
    R[RAG + LLM avec citations]
    AS[Service d'affectation à règles/scoring]
  end
  V[Superset / vues métier]
  P[Application : décision humaine]
  PG --> C --> K --> ST --> BR
  AF --> SB
  BR --> SB --> SI --> GE
  GE -->|validé| GO
  GE -->|rejet/quarantaine et rapport| SI
  GO --> M --> P
  GO --> AS --> P
  D --> R --> P
  GO --> R
  GO --> V
  P --> PG
```

## 3. Cycle de vie d'un ticket

```mermaid
stateDiagram-v2
  [*] --> Nouveau: demandeur crée le ticket
  Nouveau --> Qualification: validation champs et enregistrement
  Qualification --> Proposition: priorité et catégorie suggérées
  Proposition --> AffectationEnAttente: classement des techniciens
  AffectationEnAttente --> Affecté: responsable valide ou choisit
  AffectationEnAttente --> Qualification: responsable demande correction
  Affecté --> EnCours: technicien prend en charge
  EnCours --> Assistance: recherche RAG de sources
  Assistance --> EnCours: technicien valide/rejette la suggestion
  EnCours --> EnAttente: attente demandeur ou dépendance
  EnAttente --> EnCours: reprise
  EnCours --> Résolu: résolution documentée
  Résolu --> Clos: clôture selon politique
  Résolu --> EnCours: réouverture
  Clos --> [*]
```

Chaque changement d'état doit produire un historique horodaté et attribué à son acteur ou à son système initiateur. Les règles de transition et conditions de clôture restent à préciser.
