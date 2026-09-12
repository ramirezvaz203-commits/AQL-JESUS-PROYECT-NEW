
use prueba_jesus;


select * from Almacen.tbl_usuarios;

select * from Almacen.tblrec_Histrecibos;

select * from Almacen.tblRec_registros

select * from dbo.tblrec_materialinspeccion3

SELECT  [id_parte]
      ,[Numero_Parte]
      ,[caracteristica]
      ,[mas]
      ,[menos]
      ,[met_inspeccion]
      ,[categoria]
  FROM [mr_roca].[Almacen].[tblrec_caracteristicas]

  SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE COLUMN_NAME LIKE '%UOM%';