CREATE DATABASE 'localhost:/var/lib/firebird/3.0/data/analisissocialsanitario.fdb'
USER 'SYSDBA'
PASSWORD 'db1'
DEFAULT CHARACTER SET UTF8;


create table CondDomestico
(
    CondDomesticoID integer
        constraint CondDomestico_pk
            primary key,
    Nombre       varchar(264) not null
);

create table CondOcupacion
(
    CondOcupacionID integer
        constraint CondOcupacion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoSeguro
(
    TipoSeguroID integer
        constraint TipoSeguro_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoApoEcon
(
    TipoApoEconID integer
        constraint TipoApoEcon_pk
            primary key,
    Nombre       varchar(264) not null
);

create table CatPrestaciones
(
    CatPrestacionesID integer
        constraint CatPrestaciones_pk
            primary key,
    Nombre       varchar(264) not null
);

create table RazonTrabajo
(
    RazonTrabajoID integer
        constraint RazonTrabajo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table EscolaridadYear
(
    EscolaridadYearID integer
        constraint EscolaridadYear_pk
            primary key,
    Nombre       varchar(264) not null
);

create table CausaInasistencia
(
    CausaInasistenciaID integer
        constraint CausaInasistencia_pk
            primary key,
    Nombre       varchar(264) not null
);

create table CantDemografica
(
    CantDemoID integer
        constraint CantDemografica_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoEstrato
(
    TipoEstratoID integer
        constraint TipoEstrato_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoAtencion
(
    TipoAtencionID integer
        constraint TipoAtencion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoReportador
(
    TipoReportadorID integer
        constraint TipoReportador_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoDiscapacidad
(
    TipoDiscapacidadID integer
        constraint TipoDiscapacidad_pk
            primary key,
    Nombre       varchar(264) not null
); 

create table TipoMedida
(
    TipoMedidaID integer
        constraint TipoMedida_pk
            primary key,
    Nombre       varchar(264) not null
);

create table Institucion
(
    InstitucionID integer
        constraint Institucion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoAgresion
(
    TipoAgresionID integer
        constraint TipoAgresion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table GrupoEtnico
(
    GrupoEtnicoID integer
        constraint GrupoEtnico_pk
            primary key,
    Nombre       varchar(264) not null
);

create table EvalMedicoLegal
(
    TipoEvalID integer
        constraint EvalMedicoLegal_pk
            primary key,
    Nombre       varchar(264) not null
);

create table EvalNecropsia
(
    TipoEvalNecroID integer
        constraint EvalNecropsia_pk
            primary key,
    Nombre       varchar(264) not null
);

create table EstadoInves
(
    EstadoInvesID integer
        constraint EstadoInves_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoTrabajo
(
    TipoTrabajoID integer
        constraint TipoTrabajo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoContrato
(
    TipoContratoID integer
        constraint TipoContrato_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoJornada
(
    TipoJornadaID integer
        constraint TipoJornada_pk
            primary key,
    Nombre       varchar(264) not null
);

create table GrupoOcupacion
(
    GrupoOcupacionID integer
        constraint GrupoOcupacion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table SectorTrabajo
(
    SectorTrabajoID integer
        constraint SectorTrabajo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table Ambito
(
    AmbitoID integer
        constraint Ambito_pk
            primary key, 
    Nombre       varchar(264) not null
); 

create table TipoDenuncia
(
    TipoDenunciaID integer
        constraint TipoDenuncia_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoOcupacion
(
    TipoOcupacionID integer
        constraint TipoOcupacion_pk
            primary key,
    Nombre       varchar(264) not null,
    GrupoOcupacionID integer 
            constraint TIPOOCUPACION_GRUPO_fk
            references GRUPOOCUPACION;      
);

create table GradoOcupacion
(
    GradoOcupacionID integer
        constraint GradoOcupacion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table CategoriaTrabajo
(
    CategoriaTrabajoID integer
        constraint CategoriaTrabajo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table UbicacionAnt
(
    UbicacionAntID integer
        constraint UbicacionAnt_pk
            primary key,
    Nombre       varchar(264) not null
);

create table CatPEA
(
    CatPEAID integer
        constraint CatPEA_pk
            primary key, 
    Nombre       varchar(264) not null
); 

create table CausaEmigracion
(
    CausaEmigracionID integer
        constraint CausaEmigracion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table VectorEnfermedad
(
    VectorEnfermedadID integer
        constraint VectorEnfermedad_pk
            primary key,
    Nombre       varchar(264) not null
);

create table NacionalidadRegion
(
    NacionalidadRegionID integer
        constraint NacionalidadRegion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoSentencia
(
    TipoSentenciaID integer
        constraint TipoSentencia_pk
            primary key,
    Nombre          varchar(64)
);

create table Sexo
(
    SexoID integer
        constraint Sexo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoAreaGeografica
(
    TipoAreaGeograficaID integer
        constraint TipoAreaGeografica_pk
            primary key,
    Nombre       varchar(264) not null
);

create table OrientacionSexual
(
    OrientacionSexualID integer
        constraint OrientacionSexual_pk
            primary key,
    Nombre       varchar(264) not null
);

create table EstadoConyugal
(
    EstadoConyugalID integer
        constraint EstadoConyugal_pk
            primary key,
    Nombre       varchar(264) not null
);

create table GrupoDelito
(
    GrupoDelitoID integer
        constraint GrupoDelito_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoRegistroPNC
(
    TipoRegistroPNCID integer
        constraint TipoRegistroPNC_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoFallo
(
    TipoFalloID integer
        constraint TipoFallo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoLey
(
    TipoLeyID integer
        constraint TipoLey_pk
            primary key,
    Nombre       varchar(264) not null
);

create table NivelIngresos
(
    NivelIngresosID integer
        constraint NivelIngresos_pk
            primary key,
    Nombre       varchar(264) not null
);

create table GradoActEcon
(
    GradoActEconID integer
        constraint GradoActEcon_pk
            primary key,
    Nombre       varchar(264) not null
);

create table ConsNoTrabajo
(
    ConsNoTrabajoID integer
        constraint ConsNoTrabajo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table ConsNoDomestico
(
    ConsNoDomesticoID integer
        constraint ConsNoDomestico_pk
            primary key,
    Nombre       varchar(264) not null
);

create table GradoSubOcupado
(
    GradoSubOcupadoID integer
        constraint GradoSubOcupado_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoActNoEcon
(
    TipoActNoEconID integer
        constraint TipoActNoEcon_pk
            primary key,
    Nombre       varchar(264) not null
);

create table CausaDesempleo
(
    CausaDesempleoID integer
        constraint CausaDesempleo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table DuracionDesempleo
(
    DuracionDesempleoID integer
        constraint DuracionDesempleo_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoPNEA
(
    TipoPNEAID integer
        constraint TipoPNEA_pk
            primary key,
    Nombre       varchar(264) not null
);

create table CondTraInfantil
(
    CondTraInfantilID integer
        constraint CondTraInfantil_pk
            primary key,
    Nombre       varchar(264) not null
);

create table TipoCenso
(
    TipoCensoID integer
        constraint TipoCenso_pk
            primary key,
    Nombre       varchar(264) not null
);

create table Departamento
(
    DepartamentoID integer
        constraint Departamento_pk
            primary key,
    Nombre       varchar(264) not null,
    TasaUrbanizacion decimal(14, 2)
);

create table NivelEscolaridad
(
    NivelEscolaridadID integer
        constraint NivelEscolaridad_pk
            primary key,
    Nombre       varchar(264) not null
); 

create table TipoDiscriminacion
(
    TipoDiscriminacionID integer
        constraint TipoDiscriminacion_pk
            primary key,
    Nombre       varchar(264) not null
);

create table Involucramiento
(
    InvolucramientoID integer
        constraint Involucramiento_pk
            primary key,
    Nombre       varchar(264) not null
);

create table GrupoEtario
(
    GrupoEtarioID integer
        constraint GrupoEtario_pk
            primary key,
    Nombre       varchar(264),
    EdadInicio integer not null,
    EdadFin integer,
    EsMeses boolean default false not null
);

create table Municipio
(
    MunicipioID    integer
        constraint Municipio_pk
            primary key,
    Nombre         varchar(256) not null,
    DepartamentoID integer
        constraint Municipio_DEPARTAMENTO_fk
            references DEPARTAMENTO
);

create table Sede
(
    SedeID    integer
        constraint Sede_pk
            primary key,
    Nombre         varchar(256) not null,
    MunicipioID integer
        constraint Sede_Municipio_fk
            references Municipio
);


create table TipoDelito
(
    TipoDelitoID    integer
        constraint TipoDelito_pk
            primary key,
    Nombre         varchar(256) not null,
    GrupoDelitoID integer
        constraint TipoDelito_GrupoDelito_fk
            references GrupoDelito
);

create table Despacho
(
    DespachoID    integer
        constraint Despacho_pk
            primary key,
    Nombre         varchar(256) not null, 
    MunicipioID integer
        constraint Despacho_Municipio_fk
            references Municipio
);

create table Nacionalidad
(
    NacionalidadID    integer
        constraint Nacionalidad_pk
            primary key,
    Nombre         varchar(256) not null,
    RegionID integer
        constraint Nacionalidad_Region_fk
            references NacionalidadRegion
);

create table Persona
(
    PersonaID          integer not null
        constraint Persona_pk
            primary key,
    Edad               integer,
    EsTrabajador       boolean,
    EsAlfabeta         boolean,
    NumHijos           integer,
    OrientacionID      integer
        constraint Persona_ORIENTACIONSEXUA_fk
            references ORIENTACIONSEXUAL,
    SexoID             integer
        constraint Persona_SEXO_SEXOID_fk
            references SEXO,
    GrupoEtnicoID      integer
        constraint Persona_GRUPOETNICO_fk
            references GRUPOETNICO,
    TipoAreaGeoID      integer
        constraint Persona_TIPOAREAGEOGRAFICA_fk
            references TIPOAREAGEOGRAFICA,
    EstadoConyugalID   integer
        constraint Persona_ESTADOCONYUGAL_fk
            references ESTADOCONYUGAL,
    DepNacimientoID    integer
        constraint Persona_DEPARTAMENTO_fk
            references DEPARTAMENTO,
    NivelEscolaridadID integer
        constraint Persona_NIVELESCOLARIDAD_fk
            references NIVELESCOLARIDAD,
    NacionalidadID     integer default 1
        constraint Persona_NACIONALIDAD_fk
            references NACIONALIDAD
);

create table Infractor
(
    InfractorID   integer               not null
        constraint Infractor_pk
            primary key,
    EsEbrio       boolean default false not null,
    PersonaID     integer               not null
        constraint Infractor_PERSONA_PERSONAID_fk
            references PERSONA,
    OcupacionID   integer
        constraint Infractor_TIPOOCUPACION_fk
            references TIPOOCUPACION,
    GrupoOcuID    integer
        constraint Infractor_GRUPOOCUPACION_fk
            references GRUPOOCUPACION,
    SubGrupoOcuID integer
        constraint Infractor_GRADOSUBOCUPADO_fk
            references GRADOSUBOCUPADO
);

create table HechoDelictivo
(
    HechoDelictivoID integer not null
        constraint HechoDelictivo_pk
            primary key,
    Zona             integer,
    Fecha            date    not null,
    InfractorID      integer
        constraint HechoDelictivo_INFRACTOR_fk
            references INFRACTOR,
    DepartamentoID   integer
        constraint HechoDelictivo_DEPARTAMENTO_fk
            references DEPARTAMENTO,
    TipoDelitoID     integer
        constraint HechoDelictivo_TIPODELITO_fk
            references TIPODELITO,
    MunicipioID      integer
        constraint HechoDelictivo_MUNICIPIO_fk
            references MUNICIPIO
);

create table NECROPSIA
(
    NECROPSIAID     INTEGER not null
        constraint NECROPSIA_PK
            primary key,
    TIPOEVALNECROID INTEGER not null
        constraint NECROPSIA_EVALNECROPSIAID_FK
            unique
        constraint NECROPSIA_EVALNECROPSIAID_FK
            references EVALNECROPSIA,
    FECHA           DATE(10),
    PERSONAID       INTEGER not null
        constraint NECROPSIA_PERSONA_PERSONAID_FK
            unique
        constraint NECROPSIA_PERSONA_PERSONAID_FK
            references PERSONA,
    MUNICIPIOID     INTEGER
        constraint NECROPSIA_MUNICIPIO_FK
            unique
        constraint NECROPSIA_MUNICIPIO_FK
            references MUNICIPIO
);

create table EVALMEDICA
(
    EVALMEDICAID   INTEGER not null
        constraint EVALMEDICA_PK
            primary key,
    TIPOEVALID     INTEGER not null
        constraint EVALMEDICA_EVALMEDICOLEGAL_FK
            unique
        constraint EVALMEDICA_EVALMEDICOLEGAL_FK
            references EVALMEDICOLEGAL,
    FECHA          DATE(10),
    DEPARTAMENTOID INTEGER
        constraint EVALMEDICA_DEPARTAMENTO_FK
            unique
        constraint EVALMEDICA_DEPARTAMENTO_FK
            references DEPARTAMENTO,
    PERSONAID      INTEGER
        constraint EVALMEDICA_PERSONA_FK
            unique
        constraint EVALMEDICA_PERSONA_FK
            references PERSONA
);

create table Denuncia
(
    DenunciaID       integer               not null
        constraint Denuncia_pk
            primary key,
    EsInfoSindicado  boolean default false not null,
    Fecha            date                  not null,
    Hora             int,
    DenuncianteID    integer               not null
        constraint Denuncia_PERSONA_PERSONAID_fk
            references PERSONA,
    HechoDelictivoID integer
        constraint Denuncia_HECHODELICTIVO_fk
            references HECHODELICTIVO,
    EstadoInvesID    integer
        constraint Denuncia_ESTADOINVES_fk
            references ESTADOINVES,
    TipoDenunciaID   integer               not null
        constraint Denuncia_TIPODENUNCIA_fk
            references TIPODENUNCIA,
    MunicipioID      integer
        constraint Denuncia_MUNICIPIO_MUN_fk
            references MUNICIPIO
);

create table DenIntrafamiliar
(
    DenIntrafamiliarID integer not null
        constraint DenIntrafamiliar_pk
            primary key,
    AplicoMedidas      boolean,
    EsRecurrente       boolean,
    EsCertificada      boolean,
    CantVictimas       integer,
    ArtAplicado     integer,
    InsRemiteID        integer
        constraint DenIntrafamiliar_INSTITUN_fk_2
            references INSTITUCION,
    DenunciaID         integer
        constraint DenIntrafamiliar_DENUNCIA_fk
            references DENUNCIA,
    InsSentenciaID     integer
        constraint DenIntrafamiliar_INSTITUCIONfk
            references INSTITUCION,
    InsDenunciaID      integer
        constraint DenIntrafamiliar_INSTITUCIfk_3
            references INSTITUCION,
    TipoLeyID          integer
        constraint DenIntrafamiliar_TIPOLEY_fk
            references TIPOLEY,
    TipoMedidaID       integer
        constraint DenIntrafamiliar_TIPOMEDIDA_fk
            references TIPOMEDIDA,
    TipoReportadorID   integer
        constraint DenIntrafamiliar_TIPOREPORT_fk
            references TIPOREPORTADOR,
    TipoDiscID         integer
        constraint DenIntrafamiliar_TIPODISC_fk
            references TIPODISCAPACIDAD,
    TipoAgresionID     integer
        constraint DenIntrafamiliar_TIPOAGRE_fk
            references TIPOAGRESION
);

create table AtencionVictima
(
    AtencionID     integer not null
        constraint AtencionVictima_pk
            primary key,
    Fecha          date,
    SedeID         integer not null
        constraint AtencionVictima_SEDE_SEDEID_fk
            references SEDE,
    TipoAtencionID integer not null
        constraint AtencionVictima_TIPOATENCION_fk
            references TIPOATENCION,
    PersonaID      integer not null
        constraint AtencionVictima_PERSONA_fk
            references PERSONA,
    TipoDelitoID   integer
        constraint AtencionVictima_TIPODELITO_fk
            references TIPODELITO
);

create table Archivo
(
    ArchivoID     integer not null
        constraint Archivo_pk
            primary key,
    "Año"         integer not null,
    Cantidad      integer not null,
    TipoDelitoID  integer
        constraint Archivo_TIPODELITO_TIPODEL_fk
            references TIPODELITO,
    TipoArchivoID integer
        constraint Archivo_TIPOARCHIVO_TIPOAR_fk
            references TIPOARCHIVO
);


create table "ArchViolenNiñez"
(
    ArchivoID      integer not null
        constraint "ArchViolenNiñez_pk"
            primary key
            references ARCHIVO,
    TipoAgresionID integer not null
        constraint "ArchViolenNiñez_TIPOAGRE_fk"
            references TIPOAGRESION,
    DepartamentoID integer not null
        constraint "ArchViolenNiñez_DEPARTAM_fk"
            references DEPARTAMENTO
);


create table ArchFemicidio
(
    ArchivoID     integer not null
        constraint ArchFemicidio_pk
            primary key
            references ARCHIVO,
    EstadoInvesID integer
        constraint ArchFemicidio_ESTADOINVES_fk
            references ESTADOINVES,
    MunicipioID   integer
        constraint ArchFemicidio_MUNICIPIO_fk
            references MUNICIPIO
);

create table ArchDelito
(
    ArchivoID      integer not null
        constraint ArchDelito_pk
            primary key
            references ARCHIVO,
    DepartamentoID integer
        constraint ArchDelito_DEPARTAMENTO_fk
            references DEPARTAMENTO
);

create table ArchSentencia
(
    ArchivoID       integer not null
        constraint ArchSentencia_pk
            primary key
            references ARCHIVO,
    Fecha           date    not null,
    TipoFalloID     integer
        constraint ArchSentencia_TIPOFALLO_fk
            references TIPOFALLO,
    TipoSentenciaID integer
        constraint ArchSentencia_TIPOSENTENCIA_fk
            references TIPOSENTENCIA
);

create table SentenciaOJ
(
    SentenciaOJID  integer not null
        constraint SentenciaOJ_pk
            primary key,
    DespachoID     integer not null
        constraint SentenciaOJ_DESPACHO_fk
            references DESPACHO,
    DepartamentoID integer not null
        constraint SentenciaOJ_DEPARTAMENTO_fk
            references DEPARTAMENTO,
    ArchivoID      integer not null
        constraint SentenciaOJ_ARCHSENTENCIA_fk
            references ARCHSENTENCIA
);

create table MedSeguridad
(
    MedidaID   integer not null
        constraint MedSeguridad_pk
            primary key,
    "Año"      integer not null,
    Valor      integer not null,
    DespachoID integer not null
        constraint MedSeguridad_DESPACHO_fk
            references DESPACHO
);

create table Sentencia
(
    SentenciaID       integer
        constraint Sentencia_pk
            primary key,
    Fecha             date,
    TipoLeyID         integer
        constraint Sentencia_TIPOLEY_fk
            references TIPOLEY,
    PersonaID         integer
        constraint Sentencia_PERSONA_fk
            references PERSONA,
    DepartamentoID    integer
        constraint Sentencia_DEPARTAMENTO_fk
            references DEPARTAMENTO,
    InvolucramientoID integer
        constraint Sentencia_INVOLUCRAMIENTO_fk
            references INVOLUCRAMIENTO,
    TipoDelitoID      integer
        constraint Sentencia_TIPODELITO_fk
            references TIPODELITO,
    TipoFalloID       integer
        constraint Sentencia_TIPOFALLO_fk
            references TIPOFALLO
);

create table Exhumacion
(
    ExhumacionID   integer
        constraint Exhumacion_pk
            primary key,
    Fecha          date not null,
    DepartamentoID integer
        constraint Exhumacion_DEPARTAMENTO_fk
            references DEPARTAMENTO
);

create table CasoDiscriminacion
(
    CasoID               integer not null
        constraint CasoDiscriminacion_pk
            primary key,
    Edad                 integer not null,
    SexoID               integer
        constraint CasoDiscriminacion_SEXO_fk
            references SEXO,
    DepartamentoID       integer not null
        constraint CasoDiscriminacion_DEPARTAME_fk
            references DEPARTAMENTO,
    TipoDiscriminacionID integer
        constraint CasoDiscriminacion_TIPODISC_fk
            references TIPODISCRIMINACION,
    GrupoEtnicoID        integer
        constraint CasoDiscriminacion_GRUPOET_fk
            references GRUPOETNICO
);

create table RegistroPNC
(
    RegistroID       integer
        constraint RegistroPNC_pk
            primary key,
    Zona             integer,
    Hora             integer not null,
    Fecha            date    not null,
    SexoID           integer not null
        constraint RegistroPNC_SEXO_SEXOID_fk
            references SEXO,
    "GrupoEtarioID " integer
        constraint RegistroPNC_GRUPOETARIO_fk
            references GRUPOETARIO,
    MunicipioID      integer not null
        constraint RegistroPNC_MUNICIPIO_fk
            references MUNICIPIO,
    TipoRegistroID   integer not null
        constraint RegistroPNC_TIPOREGISTROPNC_fk
            references TIPOREGISTROPNC,
    TipoDelitoID     integer not null
        constraint RegistroPNC_TIPODELITO_fk
            references TIPODELITO
);

create table EnfermedadID
(
    EnfermedadID integer      not null
        constraint EnfermedadID_pk
            primary key,
    Nombre       varchar(256) not null,
    Codigo       varchar(16),
    VectorID     integer
        constraint EnfermedadID_VECTORENFERM_fk
            references VECTORENFERMEDAD
);

create table Censo
(
    CensoID       integer not null
        constraint Censo_pk
            primary key,
    "Año"         integer not null,
    CantidadCasos integer not null,
    SexoID        integer
        constraint Censo_SEXO_SEXOID_fk
            references SEXO,
    MunicipioID   integer not null
        constraint Censo_MUNICIPIO_MUNICI_fk
            references MUNICIPIO,
    TipoCensoID   integer not null
        constraint Censo_TIPOCENSO_TIPOCE_fk
            references TIPOCENSO,
    EnfermedadID  integer not null
        constraint Censo_ENFERMEDADID_ENFERM_fk
            references ENFERMEDADID,
    GrupoEtarioID integer
        constraint Censo_GRUPOETARIO_GRUPOET_fk
            references GRUPOETARIO
);

Can you write the pandas in morbilidad.py with the data from the csv file Datos/Violencia/Hechos-Delicitivos/Diccionarios/20240528164527eLWpCfULaJgv2r4fEn6RGLqXy5knWzmf.xlsx, and create a script for inserts to the tables Enfermedad, based on the Diagnóstico and CIE-10 columns, and with the remaining information to Censo, and also create a new TipoCenso Morbilidad Materna and GrupoEtario for them