
use MR_ROCA;


select * from dbo.tbl_INUsuarios 

select * from Almacen.tblrec_Histrecibos;

select * from Almacen.tblRec_registros where fecha_manufactura like '%2026%'; 

select * from dbo.tblrec_materialinspeccion3 where DateT like '%2026%' ; 

select * from Almacen.tblrec_caracteristicas where Numero_Parte= 'X278053480005'; 

select * from dbo.tblRec_Numpartes ;

select * from Almacen.tblrec_partprov;


  SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE COLUMN_NAME LIKE '%SKIPLOT%';


SELECT 
    c.id_parte ,
    c.Numero_Parte,
    c.caracteristica,
    c.mas,
    c.menos,
    c.met_inspeccion,
    c.categoria,
    -- Datos de descripción y ECO
    n.descripcion,
    n.Num_eco,
    -- Datos de proveedor y niveles AQL
    p.proveedor,
    p.Aql_Actual_Medible,
    p.Aql_Actual_Visual
FROM Almacen.tblrec_caracteristicas c
LEFT JOIN dbo.tblRec_Numpartes n 
    ON c.Numero_Parte = n.Num_parte -- Ajusta el nombre de la columna si es diferente en tu tabla
LEFT JOIN Almacen.tblrec_partprov p 
    ON c.Numero_Parte = p.Num_parte;

    SELECT 
    COLUMN_NAME, 
    DATA_TYPE, 
    CHARACTER_MAXIMUM_LENGTH, 
    IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'tblrec_Histrecibos';
