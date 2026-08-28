SELECT NDC,
       PRODUCT_CODE,
       ITEM_NO,
       PACK_SIZE_CODE,
       STRENGTH_CODE
FROM (
    SELECT 
        IVCITM AS NDC,
        IMPRP4 AS PRODUCT_CODE,
        IVITM AS ITEM_NO,
        IMSRP7 AS PACK_SIZE_CODE,
        IMSRP2 AS STRENGTH_CODE,
		--This partition is used to populate only unique records
        ROW_NUMBER() OVER (PARTITION BY IVCITM, IMPRP4, IVITM ORDER BY IVEXDJ DESC) as row_num
    FROM (
        SELECT IVCITM,
               TO_DATE(TO_CHAR (IVEXDJ + 1900000),'YYYYDDD') AS IVEXDJ,
               IVITM
        FROM PRODDTA.F4104
        WHERE IVXRT = 'ND'
        AND   TO_DATE(TO_CHAR(IVEXDJ + 1900000),'YYYYDDD') > SYSDATE
    ) A
    -- This left join is used to fetch STRENGTH_CODE, PACK_SIZE_CODE, PRODUCT_CODE by joining on the item number.
    LEFT JOIN (SELECT IMSRP2,IMSRP7,IMPRP4,IMITM FROM PRODDTA.F4101) B ON A.IVITM = B.IMITM
) 
WHERE row_num = 1