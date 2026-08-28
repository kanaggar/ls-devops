SELECT F42119.SDDOCO                                              DOCUMENT_ORDER_NO_INVOICE,
       F42119.SDDCTO                                              ORDER_TYPE,
	   case when F42119.SDTRDJ=0 then TO_DATE('') 
else TO_DATE(TO_CHAR(F42119.SDTRDJ+1900000),'YYYYDDD') End  Date_Order_Transaction,
	    case when F42119.SDOPDJ=0 then TO_DATE('') 
else TO_DATE(TO_CHAR(F42119.SDOPDJ+1900000),'YYYYDDD') End  DateOriginalPromisedDelivery,
       F42119.SDRCD                                               Reason_Code,
       F42119.SDSHAN                                              Address_Number_Ship_To,
       F0111_1.WWMLNM                                             F0111_1_Name_Mailing,
       F42119.SDAN8                                               Address_Number,
       F0111.WWMLNM                                               Name_Mailing,
       CASE
         WHEN CASE
                WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                ELSE 0
              END = N'0' THEN CASE
                                WHEN ( CASE
                                         WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                                         ELSE 0
                                       END = N'0' )
                                     AND ( F0150.MAPA8 > 0 ) THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                                                   || N' - '
                                                                   || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
                                ELSE N'No Level 2'
                              END
         ELSE CASE
                WHEN ( CASE
                         WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                         ELSE 0
                       END = N'1' )
                     AND ( F0150.MAPA8 > 0 ) THEN N'No Level 2'
                ELSE N'Independent'
              END
       END                                                        ID_CUSTOM_8ecc04e31a75295,
       CASE
         WHEN F0150.MAPA8 <> 0 THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                     || N' - '
                                     || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
         ELSE N'Independent'
       END                                                        ID_CUSTOM_8ee3c421ad0012,
       F5747XRF.CRZ57CS1                                          F5747XRF_CRZ57CS1,
       F5747XRF_1.CRZ57XREF                                       F5747XRF_1_CRZ57XREF,                                           
	   case when F42119.SDADDJ=0 then TO_DATE('') 
else TO_DATE(TO_CHAR(F42119.SDADDJ+1900000),'YYYYDDD') End 		 Date_Actual_Ship_Date,                                            
	   case when F42119.SDDGL=0 then TO_DATE('') 
else TO_DATE(TO_CHAR(F42119.SDDGL+1900000),'YYYYDDD') End 		 DATE_FOR_G_L_AND_VOUCHER,
       F42119.SDSHAN                                              C_Address_Number_Ship_To,
       F0111_1.WWMLNM                                             C_F0111_1_Name_Mailing,
       RTRIM(LTRIM(NVL(F0111_1.WWGNNM, N'')))
        || N' '
        || RTRIM(LTRIM(NVL(F0111_1.WWSRNM, N'')))                 ID_CUSTOM_8eccadf487035c8,
       RTRIM(LTRIM(NVL(F0116.ALADD1, N'')))
        || RTRIM(LTRIM(NVL(F0116.ALADD2, N'')))
        || RTRIM(LTRIM(NVL(F0116.ALADD3, N'')))
        || RTRIM(LTRIM(NVL(F0116.ALADD4, N'')))                   ID_CUSTOM_8ec0e224952c176,
       F0116.ALADDZ                                               Postal_Code,
       F0116.ALCTY1                                               CITY,
       F0116.ALCTR                                                COUNTRY,
       F0115.WPPH1                                                Phone_Number,
       F03012.AIABC2                                              ABC_Code_2_InvestmentInventory,
       F03012.AIABC1                                              ABC_Code_Sales,
       F03012.AIAC04                                              Category_Code_Address_Book_04,
       CASE
         WHEN F42119.SDDSC2 = N'O-.                           ' THEN N'OFFER'
         WHEN F42119.SDDSC2 = N'M-                            ' THEN N'MARCHE'
         ELSE N' '
       END                                                        ID_CUSTOM_874b660cbcb3c2e,
       F42119.SDVR02                                              REFERENCE_2,
       CASE
         WHEN ( F4201.SHORBY > N'0         ' )
              AND ( F4201.SHORBY <> N'US00WME01 ' ) THEN RTRIM(LTRIM(NVL(F4201.SHORBY, N'')))
                                                          || N' - '
                                                          || RTRIM(LTRIM(NVL(V_F0005_2.DRDL01, N'')))
         ELSE N'Order Origin Not Defined'
       END                                                        ID_CUSTOM_8042185a872471f,
       F4201.SHTKBY                                               Order_Taken_By,
       F42119.SDLITM                                              F42119_2nd_Item_Number,
       V_F0005_1.DRDL01                                           DESCRIPTION,
       F42119.SDDOC                                               Document_Voucher_Invoice_etc,                                              
	    case when F42119.SDIVD=0 then TO_DATE('') 
else TO_DATE(TO_CHAR(F42119.SDIVD+1900000),'YYYYDDD') End 		  Date_Invoice,                                           
	    case when F42119.SDDRQJ=0 then TO_DATE('') 
else TO_DATE(TO_CHAR(F42119.SDDRQJ+1900000),'YYYYDDD') End 		  Date_Requested,
       F03B11.RPPN                                                Period_Number_General_Ledger,
       CAST(F42119.SDUPRC AS FLOAT) / 10000                       Amount_Price_per_Unit,
       F42119.SDUPC1                                              Price_Code_1,
       F4102.IBSRP1                                               Sales_Catalog_Section,
       F42119.SDPTC                                               Payment_Terms_Code,
       F42119.SDRYIN                                              Payment_Instrument,
       F0116.ALADD1                                               Address_Line_1,
       F0116.ALADD2                                               Address_Line_2,
       F0116.ALADD3                                               Address_Line_3,
       F0116.ALADD4                                               Address_Line_4,
       F0111_1.WWGNNM                                             Name_Given,
       F0111_1.WWSRNM                                             Name_Surname,
       F0150.MAPA8                                                Address_Number_Parent,
       CASE
         WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
         ELSE 0
       END                                                        ID_CUSTOM_8ee1a3b5aa5eced,
       CASE
         WHEN ( CASE
                  WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                  ELSE 0
                END = N'1' )
              AND ( F0150.MAPA8 > 0 ) THEN N'No Level 2'
         ELSE N'Independent'
       END                                                        ID_CUSTOM_8ee24b1d59100ec,
       CASE
         WHEN ( CASE
                  WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                  ELSE 0
                END = N'0' )
              AND ( F0150.MAPA8 > 0 ) THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                            || N' - '
                                            || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
         ELSE N'No Level 2'
       END                                                        ID_CUSTOM_8ee25974d678488,
       F0111_2.WWMLNM                                             F0111_2_Name_Mailing,
       CASE
         WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
         ELSE 0
       END                                                        ID_CUSTOM_8ee39ac294e112,
       CASE
         WHEN ( CASE
                  WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                  ELSE 0
                END = N'1' )
              AND ( F0150.MAPA8 > 0 ) THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                            || N' - '
                                            || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
         ELSE N'Independent'
       END                                                        ID_CUSTOM_8ee3a373dbe2f66,
       CASE
         WHEN CASE
                WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                ELSE 0
              END = N'0' THEN RTRIM(LTRIM(NVL(F42119.SDAN8, -999999999)))
                               || N' - '
                               || RTRIM(LTRIM(NVL(F0111.WWMLNM, N'')))
       END                                                        ID_CUSTOM_8ee3c0e8ce25ab0,
       F4201.SHORBY                                               Ordered_By,
       V_F0005_2.DRDL01                                           V_F0005_2_DESCRIPTION,
       SUM(F42119.SDAEXP * 0.01)								  Amount_Extended_Price,
	    CASE 
		WHEN F42119.SDDCTO IN ('CA','DM','C3','C9','CQ','CR','CS','CU','DB') THEN SUM(F42119.SDPQOR * 0) ELSE SUM(F42119.SDPQOR)
		END Units_Primary_Quantity_Ordered
       /*SUM(F42119.SDPQOR)                                         Units_Primary_Quantity_Ordered */
FROM   PRODDTA.F03B11 F03B11
       LEFT JOIN PRODDTA.F42119 F42119
              /*   LEFT JOIN dwtemp416D55BB81C700_jds CO_F42119_SDCO
                   ON F42119.SDCO = CO_F42119_SDCO.CO */
         ON ( ( F03B11.RPDOC = F42119.SDDOC )
              AND ( F03B11.RPDCT = F42119.SDDCT ) )
            AND ( F03B11.RPKCO = F42119.SDKCO )
       LEFT JOIN PRODDTA.F0111 F0111_1
         ON ( F42119.SDSHAN = F0111_1.WWAN8 )
            AND ( F0111_1.WWIDLN = 0 )
       LEFT JOIN PRODDTA.F0111 F0111
         ON ( F42119.SDAN8 = F0111.WWAN8 )
            AND ( F0111.WWIDLN = 0 )
       LEFT JOIN PRODDTA.F0150 F0150
         ON F42119.SDAN8 = F0150.MAAN8
       LEFT JOIN PRODDTA.F0111 F0111_2
         ON F0150.MAPA8 = F0111_2.WWAN8
       LEFT JOIN PRODDTA.F5747XRF F5747XRF
         ON ( F42119.SDSHAN = F5747XRF.CRAN8 )
            AND ( F5747XRF.CRXRTC = N'FR' )
       LEFT JOIN PRODDTA.F5747XRF F5747XRF_1
         ON ( F42119.SDSHAN = F5747XRF_1.CRAN8 )
            AND ( F5747XRF_1.CRXRTC = N'CP' )
       LEFT JOIN PRODDTA.F0116 F0116
         ON F42119.SDAN8 = F0116.ALAN8
       LEFT JOIN PRODDTA.F0115 F0115
         ON ( F42119.SDSHAN = F0115.WPAN8 )
            AND ( F0115.WPPHTP = N'BUS1' )
       LEFT JOIN PRODDTA.F03012 F03012
         ON ( F42119.SDSHAN = F03012.AIAN8 )
            AND ( F42119.SDKCOO = F03012.AICO )
       LEFT JOIN PRODDTA.F4201 F4201
         ON ( ( F42119.SDKCOO = F4201.SHKCOO )
              AND ( F42119.SDDOCO = F4201.SHDOCO ) )
            AND ( F42119.SDDCTO = F4201.SHDCTO )
       LEFT JOIN (Select DRSY         as DRSY,
                         DRRT         as DRRT,
                         TRIM(DRKY)   as DRKY,
                         TRIM(DRDL01) as DRDL01,
                         TRIM(DRDL02) as DRDL02,
                         TRIM(DRSPHD) as DRSPHD,
                         TRIM(DRUDCO) as DRUDCO,
                         TRIM(DRHRDC) as DRHRDC,
                         TRIM(DRUSER) as DRUSER,
                         TRIM(DRPID)  as DRPID,
                         TRIM(DRUPMJ) as DRUPMJ,
                         TRIM(DRJOBN) as DRJOBN,
                         TRIM(DRUPMT) as DRUPMT
                  From   prodctl.F0005) V_F0005_2
         ON ( ( F4201.SHORBY = SUBSTR(TO_CHAR(RTRIM(LTRIM(V_F0005_2.DRKY)))
                                       || N'          ', 1, 10) )
              AND ( V_F0005_2.DRSY = N'55  ' ) )
            AND ( V_F0005_2.DRRT = N'OG' )
       LEFT JOIN PRODDTA.F4102 F4102
         ON ( F42119.SDITM = F4102.IBITM )
            AND ( F42119.SDMCU = F4102.IBMCU )
       LEFT JOIN (Select DRSY         as DRSY,
                         DRRT         as DRRT,
                         TRIM(DRKY)   as DRKY,
                         TRIM(DRDL01) as DRDL01,
                         TRIM(DRDL02) as DRDL02,
                         TRIM(DRSPHD) as DRSPHD,
                         TRIM(DRUDCO) as DRUDCO,
                         TRIM(DRHRDC) as DRHRDC,
                         TRIM(DRUSER) as DRUSER,
                         TRIM(DRPID)  as DRPID,
                         TRIM(DRUPMJ) as DRUPMJ,
                         TRIM(DRJOBN) as DRJOBN,
                         TRIM(DRUPMT) as DRUPMT
                  From   prodctl.F0005) V_F0005_1
         ON ( ( F4102.IBSRP1 = SUBSTR(TO_CHAR(RTRIM(LTRIM(V_F0005_1.DRKY)))
                                       || N'   ', 1, 3) )
              AND ( V_F0005_1.DRSY = N'41  ' ) )
            AND ( V_F0005_1.DRRT = N'S1' )
WHERE  ( (( F42119.SDKCOO IN ( N'01925' ) ))
			AND ( F03B11.RPFY IN (to_char(sysdate, 'YY'), to_char(add_months(sysdate, -12), 'YY')) )
			AND (( F03B11.RPPN IN ( 1,2,3,4,5,6,7,8,9,10,11,12 ) ))
			AND (( F42119.SDDCTO  NOT IN ( 'X8','SF') ))
			AND (( F0116.ALCTR IN ('BE') ))
        /* AND (( F4102.IBSRP1 IN ( N'1  ', N'61 ', N'7  ', N'13 ',
                                  N'2  ', N'62 ' ) )) */
								  )
GROUP  BY F42119.SDDOCO,
          F42119.SDDCTO,
          F42119.SDTRDJ,
          F42119.SDOPDJ,
          F42119.SDRCD,
          F42119.SDSHAN,
          F0111_1.WWMLNM,
          F42119.SDAN8,
          F0111.WWMLNM,
          CASE
            WHEN CASE
                   WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                   ELSE 0
                 END = N'0' THEN CASE
                                   WHEN ( CASE
                                            WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                                            ELSE 0
                                          END = N'0' )
                                        AND ( F0150.MAPA8 > 0 ) THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                                                      || N' - '
                                                                      || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
                                   ELSE N'No Level 2'
                                 END
            ELSE CASE
                   WHEN ( CASE
                            WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                            ELSE 0
                          END = N'1' )
                        AND ( F0150.MAPA8 > 0 ) THEN N'No Level 2'
                   ELSE N'Independent'
                 END
          END,
          CASE
            WHEN F0150.MAPA8 <> 0 THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                        || N' - '
                                        || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
            ELSE N'Independent'
          END,
          F5747XRF.CRZ57CS1,
          F5747XRF_1.CRZ57XREF,
          F42119.SDADDJ,
          F42119.SDDGL,
          F42119.SDSHAN,
          F0111_1.WWMLNM,
          RTRIM(LTRIM(NVL(F0111_1.WWGNNM, N'')))
           || N' '
           || RTRIM(LTRIM(NVL(F0111_1.WWSRNM, N''))),
          RTRIM(LTRIM(NVL(F0116.ALADD1, N'')))
           || RTRIM(LTRIM(NVL(F0116.ALADD2, N'')))
           || RTRIM(LTRIM(NVL(F0116.ALADD3, N'')))
           || RTRIM(LTRIM(NVL(F0116.ALADD4, N''))),
          F0116.ALADDZ,
          F0116.ALCTY1,
          F0116.ALCTR,
          F0115.WPPH1,
          F03012.AIABC2,
          F03012.AIABC1,
          F03012.AIAC04,
          CASE
            WHEN F42119.SDDSC2 = N'O-.                           ' THEN N'OFFER'
            WHEN F42119.SDDSC2 = N'M-                            ' THEN N'MARCHE'
            ELSE N' '
          END,
          F42119.SDVR02,
          CASE
            WHEN ( F4201.SHORBY > N'0         ' )
                 AND ( F4201.SHORBY <> N'US00WME01 ' ) THEN RTRIM(LTRIM(NVL(F4201.SHORBY, N'')))
                                                             || N' - '
                                                             || RTRIM(LTRIM(NVL(V_F0005_2.DRDL01, N'')))
            ELSE N'Order Origin Not Defined'
          END,
          F4201.SHTKBY,
          F42119.SDLITM,
          V_F0005_1.DRDL01,
          F42119.SDDOC,
          F42119.SDIVD,
          F42119.SDDRQJ,
          F03B11.RPPN,
          CAST(F42119.SDUPRC AS FLOAT) / 10000,
          F42119.SDUPC1,
          F4102.IBSRP1,
          F42119.SDPTC,
          F42119.SDRYIN,
          F0116.ALADD1,
          F0116.ALADD2,
          F0116.ALADD3,
          F0116.ALADD4,
          F0111_1.WWGNNM,
          F0111_1.WWSRNM,
          F0150.MAPA8,
          CASE
            WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
            ELSE 0
          END,
          CASE
            WHEN ( CASE
                     WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                     ELSE 0
                   END = N'1' )
                 AND ( F0150.MAPA8 > 0 ) THEN N'No Level 2'
            ELSE N'Independent'
          END,
          CASE
            WHEN ( CASE
                     WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                     ELSE 0
                   END = N'0' )
                 AND ( F0150.MAPA8 > 0 ) THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                               || N' - '
                                               || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
            ELSE N'No Level 2'
          END,
          F0111_2.WWMLNM,
          CASE
            WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
            ELSE 0
          END,
          CASE
            WHEN ( CASE
                     WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                     ELSE 0
                   END = N'1' )
                 AND ( F0150.MAPA8 > 0 ) THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                               || N' - '
                                               || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
            ELSE N'Independent'
          END,
          CASE
            WHEN CASE
                   WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                   ELSE 0
                 END = N'0' THEN RTRIM(LTRIM(NVL(F42119.SDAN8, -999999999)))
                                  || N' - '
                                  || RTRIM(LTRIM(NVL(F0111.WWMLNM, N'')))
          END,
          F4201.SHORBY,
          V_F0005_2.DRDL01
ORDER  BY Date_Invoice ASC,
          Address_Number ASC,
          ORDER_TYPE ASC,
          DOCUMENT_ORDER_NO_INVOICE ASC,
          Date_Order_Transaction ASC,
          Reason_Code ASC,
          Address_Number_Ship_To ASC,
          F0111_1_Name_Mailing ASC,
          Name_Mailing ASC,
          Postal_Code ASC,
          CITY ASC,
          COUNTRY ASC,
          F42119_2nd_Item_Number ASC,
          DESCRIPTION ASC,
          Date_Requested ASC,
          Address_Line_1 ASC,
          Address_Line_2 ASC,
          Address_Line_3 ASC,
          Address_Line_4 ASC,
          F5747XRF_CRZ57CS1 ASC,
          F5747XRF_1_CRZ57XREF ASC,
          Name_Given ASC,
          Name_Surname ASC,
          ABC_Code_2_InvestmentInventory ASC,
          ABC_Code_Sales ASC,
          Address_Number_Parent ASC,
          F0111_2_Name_Mailing ASC,
          Category_Code_Address_Book_04 ASC,
          Ordered_By ASC,
          V_F0005_2_DESCRIPTION ASC,
          Period_Number_General_Ledger ASC,
          Phone_Number ASC,
          Order_Taken_By ASC,
          Payment_Terms_Code ASC,
          Payment_Instrument ASC,
          REFERENCE_2 ASC,
          Document_Voucher_Invoice_etc ASC,
          Sales_Catalog_Section ASC,
          Price_Code_1 ASC,
          Amount_Price_per_Unit ASC,
          DateOriginalPromisedDelivery ASC,
          Date_Actual_Ship_Date ASC,
          DATE_FOR_G_L_AND_VOUCHER ASC,
          ID_CUSTOM_8ecc04e31a75295 ASC,
          ID_CUSTOM_8ee3c421ad0012 ASC,
          ID_CUSTOM_8eccadf487035c8 ASC,
          ID_CUSTOM_8ec0e224952c176 ASC,
          ID_CUSTOM_874b660cbcb3c2e ASC,
          ID_CUSTOM_8042185a872471f ASC,
          ID_CUSTOM_8ee1a3b5aa5eced ASC,
          ID_CUSTOM_8ee24b1d59100ec ASC,
          ID_CUSTOM_8ee25974d678488 ASC,
          ID_CUSTOM_8ee39ac294e112 ASC,
          ID_CUSTOM_8ee3a373dbe2f66 ASC,
          ID_CUSTOM_8ee3c0e8ce25ab0 ASC
