
use prueba_jesus;

select * from dbo.tblrec_caracteristicas; 
select * from dbo.tbl_INUsuarios where uNombre like '%Guillermo%';
select * from Almacen.tbl_usuarios;

select * from Almacen.tblrec_Histrecibos

select * from Almacen where Num_Parte like '%MZK%'

select * from Almacen.tblRec_registros; select * from MR_ROCA.Almacen.tblRec_registros;

select * from dbo.tblrec_materialinspeccion3 ; select * from MR_ROCA.Almacen.tblrec_Histrecibos;

SELECT  [id_parte]
      ,[Numero_Parte]
      ,[caracteristica]
      ,[mas]
      ,[menos] 
      ,[met_inspeccion]
      ,[categoria]
  FROM [mr_roca].[Almacen].[tblrec_caracteristicas] WHERE categoria = 'X677246980000'

  ALTER TABLE [almacen].[tblrec_registros]
ADD rechazos INT NOT NULL DEFAULT 0;
GO

  SELECT * FROM [mr_roca].[Almacen].[tblrec_caracteristicas] WHERE categoria = 'VISUAL'


  SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE COLUMN_NAME LIKE '%componente%';

select * from Almacen.tblrec_partprov;

CREATE TABLE [Almacen].[tblrec_partprov] (
    Num_parte VARCHAR(50),
    proveedor VARCHAR(150),
    Aql_orig_Medible FLOAT,
    Aql_orig_Visual FLOAT,
    Aql_Actual_Medible FLOAT,
    Aql_Actual_Visual FLOAT
);
GO
INSERT INTO [Almacen].[tblrec_partprov] 
    (Num_parte, proveedor, Aql_orig_Medible, Aql_orig_Visual, Aql_Actual_Medible, Aql_Actual_Visual)
VALUES 
    -- =========================================================================
    -- NÚMEROS DE PARTE PREVIOS 
    -- =========================================================================
    ('P802655000000', 'DOW SCREW PRODUCTS', 10, 10, 10, 10),
    ('C597755060002', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('L357793520000', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('C307887610000', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('C087416140000', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('S457416160000', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('B907559500004', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('X677246970000', 'PLASTIC MOLDING CO', 10, 10, 10, 10),
    ('X677246980000', 'PLASTIC MOLDING CO', 10, 10, 10, 10),
    ('B907559500002', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('C187470550001', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('C187416130001', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('C187416130000', 'EAM IO Plant Paragould', 10, 10, 10, 10),
    ('C187416120001', 'EAM IO Plant Paragould', 10, 10, 10, 10);

    select * from Almacen.tblAF_Numpartes;
    select * from dbo.tblcfa_medibles;