
use prueba_jesus;

select * from dbo.tblrec_caracteristicas; 

select * from dbo.tbl_INUsuarios where uNombre like 'Luc%';

select * from Almacen.tbl_usuarios;

select * from Almacen.tblrec_Histrecibos

select * from Almacen.tblRec_registros; select * from MR_ROCA.Almacen.tblRec_registros;

select * from dbo.tblrec_materialinspeccion3 ; select * from MR_ROCA.Almacen.tblrec_Histrecibos;

select * from dbo.tblRec_Numpartes where descripcion ='rotor';

SELECT  [id_parte]
      ,[Numero_Parte]
      ,[caracteristica]
      ,[mas]
      ,[menos] 
      ,[met_inspeccion]
      ,[categoria]
  FROM [mr_roca].[Almacen].[tblrec_caracteristicas] WHERE categoria = 'X677246980000'

 

  SELECT * FROM [mr_roca].[Almacen].[tblrec_caracteristicas] WHERE categoria = 'VISUAL'


  SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE COLUMN_NAME LIKE '%min%';

select * from Almacen.tblrec_partprov;


select * from Almacen.tblAF_Numpartes;
select * from dbo.tblcfa_medibles;

    