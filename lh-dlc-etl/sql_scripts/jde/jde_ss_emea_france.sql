SELECT XF42119_SDDOCO               DOCUMENT_ORDER_NO_INVOICE,
       XF42119_SDDCTO               ORDER_TYPE,
       case when XF42119_SDTRDJ=0 then TO_DATE('')
else TO_DATE(TO_CHAR(XF42119_SDTRDJ+1900000),'YYYYDDD') End  Date_Order_Transaction,
	   case when XF42119_SDOPDJ=0 then TO_DATE('')
else TO_DATE(TO_CHAR(XF42119_SDOPDJ+1900000),'YYYYDDD') End  DateOriginalPromisedDelivery,
       XF42119_SDRCD                Reason_Code,
       XF42119_SDSHAN               Address_Number_Ship_To,
       XF0111_1_WWMLNM              XF0111_1_Name_Mailing,
       XF42119_SDAN8                Address_Number,
       XF0111_WWMLNM                XF0111_Name_Mailing,
       XID_CUSTOM_8ecc04bf21d065    ID_CUSTOM_8ecc04e31a75295,
       XID_CUSTOM_8ee3c467e496e2    ID_CUSTOM_8ee3c421ad0012,
       XF5747XRF_CRZ57CS1           F5747XRF_CRZ57CS1,
       XF5747XRF_1_CRZ57XREF        registration_number,
       case when XF42119_SDADDJ=0 then TO_DATE('')
else TO_DATE(TO_CHAR(XF42119_SDADDJ+1900000),'YYYYDDD') End 		 Date_Actual_Ship_Date,
	   case when XF42119_SDDGL=0 then TO_DATE('')
else TO_DATE(TO_CHAR(XF42119_SDDGL+1900000),'YYYYDDD') End 		 DATE_FOR_G_L_AND_VOUCHER,
       XC_F42119_SDSHAN             C_Address_Number_Ship_To,
       XC_F0111_1_WWMLNM            C_F0111_1_Name_Mailing,
       XID_CUSTOM_8eccad46961380    ID_CUSTOM_8eccadf487035c8,
       XID_CUSTOM_8ec0e2bbe27236    ID_CUSTOM_8ec0e224952c176,
       XF0116_ALADDZ                Postal_Code,
       XF0116_ALCTY1                CITY,
       XF0116_ALCTR                 COUNTRY,
       XF0115_WPPH1                 Phone_Number,
       XF03012_AIABC2               ABC_Code_2_InvestmentInventory,
       XF03012_AIABC1               ABC_Code_Sales,
       XF03012_AIAC04               Category_Code_Address_Book_04,
       XID_CUSTOM_874b6660678146    ID_CUSTOM_874b660cbcb3c2e,
       XF42119_SDVR02               REFERENCE_2,
       XID_CUSTOM_8042189eb2f4ab    ID_CUSTOM_8042185a872471f,
       XF4201_SHTKBY                Order_Taken_By,
       XF42119_SDLITM               F42119_2nd_Item_Number,
       XV_F0005_1_DRDL01            DESCRIPTION,
       XF42119_SDDOC                Document_Voucher_Invoice_etc,
       case when XF42119_SDIVD=0 then TO_DATE('')
else TO_DATE(TO_CHAR(XF42119_SDIVD+1900000),'YYYYDDD') End 		  Date_Invoice,
	    case when XF42119_SDDRQJ=0 then TO_DATE('')
else TO_DATE(TO_CHAR(XF42119_SDDRQJ+1900000),'YYYYDDD') End 		  Date_Requested,
       XF03B11_RPPN                 Period_Number_General_Ledger,
       XF42119_SDUPRC               Amount_Price_per_Unit,
       XF42119_SDUPC1               Price_Code_1,
       XF4102_IBSRP1                Sales_Catalog_Section,
       XF42119_SDPTC                Payment_Terms_Code,
       XF42119_SDRYIN               Payment_Instrument,
       XF0116_ALADD1                Address_Line_1,
       XF0116_ALADD2                Address_Line_2,
       XF0116_ALADD3                Address_Line_3,
       XF0116_ALADD4                Address_Line_4,
       XF0111_1_WWGNNM              Name_Given,
       XF0111_1_WWSRNM              Name_Surname,
       XF0150_MAPA8                 Address_Number_Parent,
       XID_CUSTOM_8ee1a381c91ff9    ID_CUSTOM_8ee1a3b5aa5eced,
       XID_CUSTOM_8ee24bc0fba6c4    ID_CUSTOM_8ee24b1d59100ec,
       XID_CUSTOM_8ee259a8a198d8    ID_CUSTOM_8ee25974d678488,
       XF0111_2_WWMLNM              XF0111_2_Name_Mailing,
       XID_CUSTOM_8ee39aef1fd3ba    ID_CUSTOM_8ee39ac294e112,
       XID_CUSTOM_8ee3a3561512ae    ID_CUSTOM_8ee3a373dbe2f66,
       XID_CUSTOM_8ee3c078be14d8    ID_CUSTOM_8ee3c0e8ce25ab0,
       XF4201_SHORBY                Ordered_By,
       XV_F0005_2_DRDL01            V_F0005_2_DESCRIPTION,
       SUM(ZReportColumn10001)      Amount_Extended_Price,
       SUM(ZReportColumn20001)      Units_Primary_Quantity_Ordered,
       SUM(XRowIDX_F42119_0_XRowID) RowIDX_F42119_0_XRowID,
       SUM(XRowIDX_F42119_1_XRowID) RowIDX_F42119_1_XRowID,
       SUM(XRowIDX_F42119_2_XRowID) RowIDX_F42119_2_XRowID
FROM   (SELECT DISTINCT F42119.SDDOCO                                                        XF42119_SDDOCO,
                        F42119.SDDCTO                                                        XF42119_SDDCTO,
                        F42119.SDTRDJ                                                        XF42119_SDTRDJ,
                        F42119.SDOPDJ                                                        XF42119_SDOPDJ,
                        F42119.SDRCD                                                         XF42119_SDRCD,
                        F42119.SDSHAN                                                        XF42119_SDSHAN,
                        F0111_1.WWMLNM                                                       XF0111_1_WWMLNM,
                        F42119.SDAN8                                                         XF42119_SDAN8,
                        F0111.WWMLNM                                                         XF0111_WWMLNM,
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
                        END                                                                  XID_CUSTOM_8ecc04bf21d065,
                        CASE
                          WHEN F0150.MAPA8 <> 0 THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                                      || N' - '
                                                      || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
                          ELSE N'Independent'
                        END                                                                  XID_CUSTOM_8ee3c467e496e2,
                        F5747XRF.CRZ57CS1                                                    XF5747XRF_CRZ57CS1,
                        F5747XRF_1.CRZ57XREF                                                 XF5747XRF_1_CRZ57XREF,
                        F42119.SDADDJ                                                        XF42119_SDADDJ,
                        F42119.SDDGL                                                         XF42119_SDDGL,
                        F42119.SDSHAN                                                        XC_F42119_SDSHAN,
                        F0111_1.WWMLNM                                                       XC_F0111_1_WWMLNM,
                        RTRIM(LTRIM(NVL(F0111_1.WWGNNM, N'')))
                         || N' '
                         || RTRIM(LTRIM(NVL(F0111_1.WWSRNM, N'')))                           XID_CUSTOM_8eccad46961380,
                        RTRIM(LTRIM(NVL(F0116.ALADD1, N'')))
                         || RTRIM(LTRIM(NVL(F0116.ALADD2, N'')))
                         || RTRIM(LTRIM(NVL(F0116.ALADD3, N'')))
                         || RTRIM(LTRIM(NVL(F0116.ALADD4, N'')))                             XID_CUSTOM_8ec0e2bbe27236,
                        F0116.ALADDZ                                                         XF0116_ALADDZ,
                        F0116.ALCTY1                                                         XF0116_ALCTY1,
                        F0116.ALCTR                                                          XF0116_ALCTR,
                        F0115.WPPH1                                                          XF0115_WPPH1,
                        F03012.AIABC2                                                        XF03012_AIABC2,
                        F03012.AIABC1                                                        XF03012_AIABC1,
                        F03012.AIAC04                                                        XF03012_AIAC04,
                        CASE
                          WHEN F42119.SDDSC2 = N'O-.                           ' THEN N'OFFER'
                          WHEN F42119.SDDSC2 = N'M-                            ' THEN N'MARCHE'
                          ELSE N' '
                        END                                                                  XID_CUSTOM_874b6660678146,
                        F42119.SDVR02                                                        XF42119_SDVR02,
                        CASE
                          WHEN ( F4201.SHORBY > N'0         ' )
                               AND ( F4201.SHORBY <> N'US00WME01 ' ) THEN RTRIM(LTRIM(NVL(F4201.SHORBY, N'')))
                                                                           || N' - '
                                                                           || RTRIM(LTRIM(NVL(V_F0005_2.DRDL01, N'')))
                          ELSE N'Order Origin Not Defined'
                        END                                                                  XID_CUSTOM_8042189eb2f4ab,
                        F4201.SHTKBY                                                         XF4201_SHTKBY,
                        F42119.SDLITM                                                        XF42119_SDLITM,
                        V_F0005_1.DRDL01                                                     XV_F0005_1_DRDL01,
                        F42119.SDDOC                                                         XF42119_SDDOC,
                        F42119.SDIVD                                                         XF42119_SDIVD,
                        F42119.SDDRQJ                                                        XF42119_SDDRQJ,
                        F03B11.RPPN                                                          XF03B11_RPPN,
                        CAST(F42119.SDUPRC AS FLOAT) / 10000                                 XF42119_SDUPRC,
                        F42119.SDUPC1                                                        XF42119_SDUPC1,
                        F4102.IBSRP1                                                         XF4102_IBSRP1,
                        F42119.SDPTC                                                         XF42119_SDPTC,
                        F42119.SDRYIN                                                        XF42119_SDRYIN,
                        F0116.ALADD1                                                         XF0116_ALADD1,
                        F0116.ALADD2                                                         XF0116_ALADD2,
                        F0116.ALADD3                                                         XF0116_ALADD3,
                        F0116.ALADD4                                                         XF0116_ALADD4,
                        F0111_1.WWGNNM                                                       XF0111_1_WWGNNM,
                        F0111_1.WWSRNM                                                       XF0111_1_WWSRNM,
                        F0150.MAPA8                                                          XF0150_MAPA8,
                        CASE
                          WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                          ELSE 0
                        END                                                                  XID_CUSTOM_8ee1a381c91ff9,
                        CASE
                          WHEN ( CASE
                                   WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                                   ELSE 0
                                 END = N'1' )
                               AND ( F0150.MAPA8 > 0 ) THEN N'No Level 2'
                          ELSE N'Independent'
                        END                                                                  XID_CUSTOM_8ee24bc0fba6c4,
                        CASE
                          WHEN ( CASE
                                   WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                                   ELSE 0
                                 END = N'0' )
                               AND ( F0150.MAPA8 > 0 ) THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                                             || N' - '
                                                             || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
                          ELSE N'No Level 2'
                        END                                                                  XID_CUSTOM_8ee259a8a198d8,
                        F0111_2.WWMLNM                                                       XF0111_2_WWMLNM,
                        CASE
                          WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                          ELSE 0
                        END                                                                  XID_CUSTOM_8ee39aef1fd3ba,
                        CASE
                          WHEN ( CASE
                                   WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                                   ELSE 0
                                 END = N'1' )
                               AND ( F0150.MAPA8 > 0 ) THEN RTRIM(LTRIM(NVL(F0150.MAPA8, -999999999)))
                                                             || N' - '
                                                             || RTRIM(LTRIM(NVL(F0111_2.WWMLNM, N'')))
                          ELSE N'Independent'
                        END                                                                  XID_CUSTOM_8ee3a3561512ae,
                        CASE
                          WHEN CASE
                                 WHEN F42119.SDSHAN = F42119.SDAN8 THEN 1
                                 ELSE 0
                               END = N'0' THEN RTRIM(LTRIM(NVL(F42119.SDAN8, -999999999)))
                                                || N' - '
                                                || RTRIM(LTRIM(NVL(F0111.WWMLNM, N'')))
                        END                                                                  XID_CUSTOM_8ee3c078be14d8,
                        F4201.SHORBY                                                         XF4201_SHORBY,
                        V_F0005_2.DRDL01                                                     XV_F0005_2_DRDL01,
                        (F42119.SDAEXP * 0.01)              								 ZReportColumn10001,
                     /*   F42119.SDPQOR                                                        ZReportColumn20001,*/
						CASE
							WHEN F42119.SDDCTO IN ('CA','DM','C3','C9','CQ','CR','CS','CU','DB') THEN (F42119.SDPQOR * 0) ELSE F42119.SDPQOR
						END	ZReportColumn20001,
                        F42119.SDKCOO                                                        PK__F42119__SDKCOO,
                        F42119.SDLNID                                                        PK__F42119__SDLNID,
                        DBMS_UTILITY.GET_HASH_VALUE(TO_CHAR(F42119.SDKCOO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDDOCO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDDCTO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDLNID)
                                                     || N'_InDeX_0_SaLt', -1048576, 2097152) XRowIDX_F42119_0_XRowID,
                        DBMS_UTILITY.GET_HASH_VALUE(TO_CHAR(F42119.SDKCOO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDDOCO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDDCTO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDLNID)
                                                     || N'_InDeX_1_SaLt', -1048576, 2097152) XRowIDX_F42119_1_XRowID,
                        DBMS_UTILITY.GET_HASH_VALUE(TO_CHAR(F42119.SDKCOO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDDOCO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDDCTO)
                                                     || N'_ISS_'
                                                     || TO_CHAR(F42119.SDLNID)
                                                     || N'_InDeX_2_SaLt', -1048576, 2097152) XRowIDX_F42119_2_XRowID
        FROM   PRODDTA.F03B11 F03B11
               LEFT JOIN PRODDTA.F42119 F42119
                        /* LEFT JOIN dwtemp729F50D63E3781F_jds CO_F42119_SDCO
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
        WHERE  ( (( F42119.SDKCOO IN ( N'01930' ) ))
                 AND (( F03012.AIAC04 IN ( N'PHA' ) ))
				 AND ( F03B11.RPFY IN (to_char(sysdate, 'YY'), to_char(add_months(sysdate, -12), 'YY')) )
				 AND (( F03B11.RPPN IN ( 1,2,3,4,5,6,7,8,9,10,11,12) ))
				 AND (( F42119.SDDCTO NOT IN ('CJ','SM','X8') ))
				 AND (( F42119.SDRCD NOT IN ('BON','CSV') ))
				 AND (( F0116.ALCTR IN ('FR') ))
				 )
	) RawF42119
GROUP  BY XF42119_SDDOCO,
          XF42119_SDDCTO,
          XF42119_SDTRDJ,
          XF42119_SDOPDJ,
          XF42119_SDRCD,
          XF42119_SDSHAN,
          XF0111_1_WWMLNM,
          XF42119_SDAN8,
          XF0111_WWMLNM,
          XID_CUSTOM_8ecc04bf21d065,
          XID_CUSTOM_8ee3c467e496e2,
          XF5747XRF_CRZ57CS1,
          XF5747XRF_1_CRZ57XREF,
          XF42119_SDADDJ,
          XF42119_SDDGL,
          XC_F42119_SDSHAN,
          XC_F0111_1_WWMLNM,
          XID_CUSTOM_8eccad46961380,
          XID_CUSTOM_8ec0e2bbe27236,
          XF0116_ALADDZ,
          XF0116_ALCTY1,
          XF0116_ALCTR,
          XF0115_WPPH1,
          XF03012_AIABC2,
          XF03012_AIABC1,
          XF03012_AIAC04,
          XID_CUSTOM_874b6660678146,
          XF42119_SDVR02,
          XID_CUSTOM_8042189eb2f4ab,
          XF4201_SHTKBY,
          XF42119_SDLITM,
          XV_F0005_1_DRDL01,
          XF42119_SDDOC,
          XF42119_SDIVD,
          XF42119_SDDRQJ,
          XF03B11_RPPN,
          XF42119_SDUPRC,
          XF42119_SDUPC1,
          XF4102_IBSRP1,
          XF42119_SDPTC,
          XF42119_SDRYIN,
          XF0116_ALADD1,
          XF0116_ALADD2,
          XF0116_ALADD3,
          XF0116_ALADD4,
          XF0111_1_WWGNNM,
          XF0111_1_WWSRNM,
          XF0150_MAPA8,
          XID_CUSTOM_8ee1a381c91ff9,
          XID_CUSTOM_8ee24bc0fba6c4,
          XID_CUSTOM_8ee259a8a198d8,
          XF0111_2_WWMLNM,
          XID_CUSTOM_8ee39aef1fd3ba,
          XID_CUSTOM_8ee3a3561512ae,
          XID_CUSTOM_8ee3c078be14d8,
          XF4201_SHORBY,
          XV_F0005_2_DRDL01
ORDER  BY Date_Invoice ASC,
          Address_Number ASC,
          ORDER_TYPE ASC,
          DOCUMENT_ORDER_NO_INVOICE ASC,
          Date_Order_Transaction ASC,
          Reason_Code ASC,
          Address_Number_Ship_To ASC,
          XF0111_1_Name_Mailing ASC,
          XF0111_Name_Mailing ASC,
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
          registration_number ASC,
          Name_Given ASC,
          Name_Surname ASC,
          ABC_Code_2_InvestmentInventory ASC,
          ABC_Code_Sales ASC,
          Address_Number_Parent ASC,
          XF0111_2_Name_Mailing ASC,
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
