SELECT RawF4211.XF03B11_RPFY              Fiscal_Year,
       RawF4211.XF03B11_RPPN              PeriodNumberGeneralLedger,
       RawF4211.XF03012_AICMC2            Commission_Code_2,
       RawF4211.XF0101_2_ABALPH           F0101_2_Name_alpha,
       RawF4211.XF03012_AICMC1            Commission_Code_1,
       RawF4211.XF0101_3_ABALPH           F0101_3_Name_alpha,
       RawF4211.XF4201_SHCARS             Carrier_Number,
       RawF4211.XF0111_2_WWMLNM           F0111_2_Name_Mailing,
       RawF4211.XID_CUSTOM_8175d9dc2e6f50 ID_CUSTOM_8175d9dd6140c50,
       RawF4211.XID_CUSTOM_8144f2f89f3b9d ID_CUSTOM_8144f2441be0951,
       RawF4211.XVF5542010LINK_IT6faad927 VF5542010LINK_ITAa1d3b61b,
       RawF4211.XF03012_AICPGP            Customer_Price_Group,
       RawF4211.XF03012_AIAC01            CategoryCodeAddressBook01,
       RawF4211.XF03012_AIAC04            CategoryCodeAddressBook04,
       RawF4211.XF03012_AIAC15            CategoryCodeAddressBook15,
       RawF4211.XF4211_SDAN8              Address_Number,
       RawF4211.XF0111_WWMLNM             F0111_Name_Mailing,
       RawF4211.XF4211_SDLITM             F4211_2nd_Item_Number,
       RawF4211.XF4211_SDDSC1             F4211_Description,
       RawF4211.XF4211_SDKCOO             Order_Company_Order_Number,
       RawF4211.XC_F4211_SDDCTO           C_F4211_Order_Type,
       RawF4211.XF4211_SDDCTO             F4211_Order_Type,
       RawF4211.XF4211_SDDOCO             Document_Order_No_Invoice,
       RawF4211.XF4211_SDLNID             Line_Number,
       RawF4211.XF4211_SDOORN             Original_Order_Number,
       RawF4211.XF4211_SDVR01             Reference,
       RawF4211.XF574205_SNZ57DDT         F574205_SNZ57DDT,
       RawF4211.XF03B11_RPICU             Batch_Number,
       RawF4211.XC_F4211_SDPTC            C_F4211_PaymentTermsCode,
       RawF4211.XF4211_SDPTC              F4211_PaymentTermsCode,
       RawF4211.XF03012_AIRYIN            Payment_Instrument,
	   case when RawF4211.XF4211_SDDGL=0 then TO_DATE('') else 
	   TO_DATE(TO_CHAR(RawF4211.XF4211_SDDGL+1900000),'YYYYDDD') End DATE_FOR_G_L_AND_VOUCHER,
       RawF4211.XV_F0005_DRDL01           V_F0005_Description,
       RawF4211.XV_F0005_1_DRDL01         V_F0005_1_Description,
       RawF4211.XID_CUSTOM_8d1f34f84c620f ID_CUSTOM_8d1f3414bbd9a3b,
       RawF4211.XC_F4211_SDRCD            C_F4211_Reason_Code,
       RawF4211.XF4211_SDRCD              F4211_Reason_Code,
       RawF4211.XC_F4201_SHHOLD           C_F4201_Hold_Orders_Code,
       RawF4211.XF4201_SHHOLD             F4201_Hold_Orders_Code,
	   case when RawF4211.XF4211_SDTRDJ=0 then TO_DATE('') else TO_DATE(TO_CHAR(RawF4211.XF4211_SDTRDJ+1900000),'YYYYDDD') End Date_Order_Transaction,
	   case when RawF4211.XF4211_SDIVD=0 then TO_DATE('') else TO_DATE(TO_CHAR(RawF4211.XF4211_SDIVD+1900000),'YYYYDDD') End Date_Invoice,
	   case when RawF4211.XF4211_SDADDJ=0 then TO_DATE('') else TO_DATE(TO_CHAR(RawF4211.XF4211_SDADDJ+1900000),'YYYYDDD') End Date_Actual_Ship_Date,
       RawF4211.XF4211_SDDCT              Document_Type,
       RawF4211.XF4211_SDDOC              Document_Voucher_Invoice,
       RawF4211.XF4211_SDPSN              Pick_Slip_Number,
       RawF4211.XF4211_SDLOTN             Lot_Serial_Number,
       RawF4211.XC_F4211_SDLTTR           C_F4211_StatusCodeLast,
       RawF4211.XF4211_SDLTTR             F4211_StatusCodeLast,
       RawF4211.XC_F4211_SDNXTR           C_F4211_StatusCodeNext,
       RawF4211.XF4211_SDNXTR             F4211_StatusCodeNext,
       RawF4211.XF0116_ALCTR              F0116_Country,
       RawF4211.XF0101_ABAC25             F0101_CategoryCodeAddrBook25,
       RawF4211.XF0116_ALCOUN             F0116_County,
       RawF4211.XF0116_ALCTY1             F0116_City,
       RawF4211.XID_CUSTOM_8d2105224f6773 ID_CUSTOM_8d2105924b29b37,
       RawF4211.XF0101_ABAC11             Sales_Region,
       RawF4211.XF4211_SDSHAN             Address_Number_Ship_To,
       RawF4211.XF0111_1_WWMLNM           F0111_1_Name_Mailing,
       RawF4211.XF0116_1_ALCTR            F0116_1_Country,
       RawF4211.XF0101_1_ABAC25           F0101_1_CategoryCodeAddrBook25,
       RawF4211.XF0116_1_ALCOUN           F0116_1_County,
       RawF4211.XF0116_1_ALCTY1           F0116_1_City,
       RawF4211.XF0116_1_ALADDZ           Postal_Code,
       RawF4211.XID_CUSTOM_8d212cd12ad51e ID_CUSTOM_8d212c64ad66f1e,
       RawF4211.XF4211_SDCRCD             Currency_Code_From,
       RawF4211.XF0101_1_ABTAX            Tax_ID,
       RawF4211.XID_CUSTOM_8d1fa08c669769 ID_CUSTOM_8d1fa0d7b3d3dbd,
       RawF4211.XF4211_SDUPRC             Amount_Price_per_Unit,
       RawF4211.XF4211_SDUNCS             Amount_Unit_Cost,
       RawF4211.XF4211_SDSO08             Price_Adjust_Line_Indicator,
       RawF4211.XF4211_SDUPC1             Price_Code_1,
       RawF4211.XF4211_SDURCD             User_Reserved_Code,
       RawF4211.XF0116_ALADD1             Address_Line_1,
       RawF4211.XF0116_1_ALADD1           F0116_1_Address_Line_1,
       RawF4211.XF0116_ALADD2             F0116_Address_Line_2,
       RawF4211.XF0116_1_ALADD2           F0116_1_Address_Line_2,
       RawF4211.XF0116_ALADD3             F0116_Address_Line_3,
       RawF4211.XF0116_1_ALADD3           F0116_1_Address_Line_3,
       RawF4211.XF0116_ALADD4             F0116_Address_Line_4,
       RawF4211.XF0116_1_ALADD4           F0116_1_Address_Line_4,
       SUM(RawF4211.ZReportColumn10001)   Units_Order_Transaction_Qty,
       SUM(RawF4211.ZReportColumn20001)   Units_Qnty_Canceled_Scrapped,
       SUM(RawF4211.ZReportColumn30001)   Quantity_shipped,
       SUM(RawF4211.ZReportColumn40001)   Units_Qty_Backordered_Held,
       SUM(RawF4211.ZReportColumn50001)   Units_Future_Qnty_Committed,
       SUM(RawF4211.ZReportColumn60001)   Amount_Extended_Price,
       SUM(RawF4211.ZReportColumn70001)   Amount_Open,
       SUM(RawF4211.ZReportColumn80001)   Amount_Extended_Cost
FROM   (SELECT DISTINCT F03B11.RPFY                                         XF03B11_RPFY,
                        F03B11.RPPN                                         XF03B11_RPPN,
                        F03012.AICMC2                                       XF03012_AICMC2,
                        F0101_2.ABALPH                                      XF0101_2_ABALPH,
                        F03012.AICMC1                                       XF03012_AICMC1,
                        F0101_3.ABALPH                                      XF0101_3_ABALPH,
                        F4201.SHCARS                                        XF4201_SHCARS,
                        F0111_2.WWMLNM                                      XF0111_2_WWMLNM,
                        CASE
                          WHEN VF5542010LINK_ITA40383f94.SRCMC2 IS NULL THEN VF5542010LINK_ITAae9c6ce4.SRCMC2
                          ELSE VF5542010LINK_ITA40383f94.SRCMC2
                        END                                                 XID_CUSTOM_8175d9dc2e6f50,
                        CASE
                          WHEN VF5542010LINK_ITA40383f94.SRCMC2 IS NULL THEN F0111_6.WWMLNM
                          ELSE F0111_5.WWMLNM
                        END                                                 XID_CUSTOM_8144f2f89f3b9d,
                        VF5542010LINK_ITA40383f94.SRCMC2                    XVF5542010LINK_IT6faad927,
                        F03012.AICPGP                                       XF03012_AICPGP,
                        F03012.AIAC01                                       XF03012_AIAC01,
                        F03012.AIAC04                                       XF03012_AIAC04,
                        F03012.AIAC15                                       XF03012_AIAC15,
                        F4211.SDAN8                                         XF4211_SDAN8,
                        F0111.WWMLNM                                        XF0111_WWMLNM,
                        F4211.SDLITM                                        XF4211_SDLITM,
                        F4211.SDDSC1                                        XF4211_SDDSC1,
                        F4211.SDKCOO                                        XF4211_SDKCOO,
                        F4211.SDDCTO                                        XC_F4211_SDDCTO,
                        F4211.SDDCTO                                        XF4211_SDDCTO,
                        F4211.SDDOCO                                        XF4211_SDDOCO,
                        CAST(F4211.SDLNID AS FLOAT) / 1000                  XF4211_SDLNID,
                        F4211.SDOORN                                        XF4211_SDOORN,
                        F4211.SDVR01                                        XF4211_SDVR01,
                        F574205.SNZ57DDT                                    XF574205_SNZ57DDT,
                        F03B11.RPICU                                        XF03B11_RPICU,
                        F4211.SDPTC                                         XC_F4211_SDPTC,
                        F4211.SDPTC                                         XF4211_SDPTC,
                        F03012.AIRYIN                                       XF03012_AIRYIN,
                        F4211.SDDGL                                         XF4211_SDDGL,
                        V_F0005.DRDL01                                      XV_F0005_DRDL01,
                        V_F0005_1.DRDL01                                    XV_F0005_1_DRDL01,
                        CASE
                          WHEN ( F4211.SDUPC1 = N'F ' )
                                OR ( F4211.SDUPC1 = N'T ' ) THEN N'FREE OF CHARGE LINE'
                          WHEN F4211.SDSO08 = N'3' THEN N'FREE GOODS'
                          ELSE N'NOT FREE OF CHARGE'
                        END                                                 XID_CUSTOM_8d1f34f84c620f,
                        F4211.SDRCD                                         XC_F4211_SDRCD,
                        F4211.SDRCD                                         XF4211_SDRCD,
                        F4201.SHHOLD                                        XC_F4201_SHHOLD,
                        F4201.SHHOLD                                        XF4201_SHHOLD,
                        F4211.SDTRDJ                                        XF4211_SDTRDJ,
                        F4211.SDIVD                                         XF4211_SDIVD,
                        F4211.SDADDJ                                        XF4211_SDADDJ,
                        F4211.SDDCT                                         XF4211_SDDCT,
                        F4211.SDDOC                                         XF4211_SDDOC,
                        F4211.SDPSN                                         XF4211_SDPSN,
                        F4211.SDLOTN                                        XF4211_SDLOTN,
                        F4211.SDLTTR                                        XC_F4211_SDLTTR,
                        F4211.SDLTTR                                        XF4211_SDLTTR,
                        F4211.SDNXTR                                        XC_F4211_SDNXTR,
                        F4211.SDNXTR                                        XF4211_SDNXTR,
                        F0116.ALCTR                                         XF0116_ALCTR,
                        F0101.ABAC25                                        XF0101_ABAC25,
                        F0116.ALCOUN                                        XF0116_ALCOUN,
                        F0116.ALCTY1                                        XF0116_ALCTY1,
                        RTRIM(LTRIM(NVL(F0116.ALADD1, N'')))
                         || RTRIM(LTRIM(NVL(F0116.ALADD2, N'')))
                         || RTRIM(LTRIM(NVL(F0116.ALADD3, N'')))
                         || RTRIM(LTRIM(NVL(F0116.ALADD4, N'')))            XID_CUSTOM_8d2105224f6773,
                        F0101.ABAC11                                        XF0101_ABAC11,
                        F4211.SDSHAN                                        XF4211_SDSHAN,
                        F0111_1.WWMLNM                                      XF0111_1_WWMLNM,
                        F0116_1.ALCTR                                       XF0116_1_ALCTR,
                        F0101_1.ABAC25                                      XF0101_1_ABAC25,
                        F0116_1.ALCOUN                                      XF0116_1_ALCOUN,
                        F0116_1.ALCTY1                                      XF0116_1_ALCTY1,
                        F0116_1.ALADDZ                                      XF0116_1_ALADDZ,
                        RTRIM(LTRIM(NVL(F0116_1.ALADD1, N'')))
                         || RTRIM(LTRIM(NVL(F0116_1.ALADD2, N'')))
                         || RTRIM(LTRIM(NVL(F0116_1.ALADD3, N'')))
                         || RTRIM(LTRIM(NVL(F0116_1.ALADD4, N'')))          XID_CUSTOM_8d212cd12ad51e,
                        F4211.SDCRCD                                        XF4211_SDCRCD,
                        F0101_1.ABTAX                                       XF0101_1_ABTAX,
                        CASE
                          WHEN F4211.SDURCD = N'1 ' THEN N'CMS ALLOCATION CONSUMED'
                          WHEN F4211.SDURCD = N'2 ' THEN N'CANCELED LINE - HAD CONSUMED CMS ALLOCATION'
                          ELSE N'CMS ALLOCATION NOT CONSUMED'
                        END                                                 XID_CUSTOM_8d1fa08c669769,
                        CAST(F4211.SDUPRC AS FLOAT) / 10000                 XF4211_SDUPRC,
                        CAST(F4211.SDUNCS AS FLOAT) / 10000                 XF4211_SDUNCS,
                        F4211.SDSO08                                        XF4211_SDSO08,
                        F4211.SDUPC1                                        XF4211_SDUPC1,
                        F4211.SDURCD                                        XF4211_SDURCD,
                        F0116.ALADD1                                        XF0116_ALADD1,
                        F0116_1.ALADD1                                      XF0116_1_ALADD1,
                        F0116.ALADD2                                        XF0116_ALADD2,
                        F0116_1.ALADD2                                      XF0116_1_ALADD2,
                        F0116.ALADD3                                        XF0116_ALADD3,
                        F0116_1.ALADD3                                      XF0116_1_ALADD3,
                        F0116.ALADD4                                        XF0116_ALADD4,
                        F0116_1.ALADD4                                      XF0116_1_ALADD4,
                        CASE 
							WHEN F4211.SDDCTO IN ('CA','DM','C3','C9','CQ','CR','CS','CU','DB') THEN (F4211.SDSOQS) ELSE F4211.SDUORG
						END	ZReportColumn10001,
                        F4211.SDSOCN                                        ZReportColumn20001,
                        CASE 
							WHEN F4211.SDDCTO IN ('CA','DM','C3','C9','CQ','CR','CS','CU','DB') OR F4211.SDNXTR < 560 THEN (F4211.SDSOQS)  ELSE F4211.SDSOQS
						END	ZReportColumn30001,
                        F4211.SDSOBK                                        ZReportColumn40001,
                        F4211.SDSONE                                        ZReportColumn50001,
                        (F4211.SDAEXP * 0.01) 								ZReportColumn60001,
                        (F4211.SDAOPN * 0.01) 								ZReportColumn70001,
                        (F4211.SDECST * 0.01) 								ZReportColumn80001,
                        F4211.SDLNID                                        PK__F4211__SDLNID
        FROM   (SELECT F4211.SDKCOO,
                       F4211.SDDOCO,
                       F4211.SDDCTO,
                       F4211.SDLNID,
                       F4211.SDSFXO,
                       F4211.SDMCU,
                       F4211.SDCO,
                       F4211.SDOKCO,
                       F4211.SDOORN,
                       F4211.SDOCTO,
                       F4211.SDOGNO,
                       F4211.SDRKCO,
                       F4211.SDRORN,
                       F4211.SDRCTO,
                       F4211.SDRLLN,
                       F4211.SDDMCT,
                       F4211.SDDMCS,
                       F4211.SDAN8,
                       F4211.SDSHAN,
                       F4211.SDPA8,
                       F4211.SDDRQJ,
                       F4211.SDTRDJ,
                       F4211.SDPDDJ,
                       F4211.SDADDJ,
                       F4211.SDIVD,
                       F4211.SDCNDJ,
                       F4211.SDDGL,
                       F4211.SDRSDJ,
                       F4211.SDPEFJ,
                       F4211.SDPPDJ,
                       F4211.SDVR01,
                       F4211.SDVR02,
                       F4211.SDITM,
                       F4211.SDLITM,
                       F4211.SDAITM,
                       F4211.SDLOCN,
                       F4211.SDLOTN,
                       F4211.SDFRGD,
                       F4211.SDTHGD,
                       F4211.SDFRMP,
                       F4211.SDTHRP,
                       F4211.SDEXDP,
                       F4211.SDDSC1,
                       F4211.SDDSC2,
                       F4211.SDLNTY,
                       F4211.SDNXTR,
                       F4211.SDLTTR,
                       F4211.SDEMCU,
                       F4211.SDRLIT,
                       F4211.SDKTLN,
                       F4211.SDCPNT,
                       F4211.SDRKIT,
                       F4211.SDKTP,
                       F4211.SDSRP1,
                       F4211.SDSRP2,
                       F4211.SDSRP3,
                       F4211.SDSRP4,
                       F4211.SDSRP5,
                       F4211.SDPRP1,
                       F4211.SDPRP2,
                       F4211.SDPRP3,
                       F4211.SDPRP4,
                       F4211.SDPRP5,
                       F4211.SDUOM,
                       F4211.SDUORG,
                       F4211.SDSOQS,
                       F4211.SDSOBK,
                       F4211.SDSOCN,
                       F4211.SDSONE,
                       F4211.SDUOPN,
                       F4211.SDQTYT,
                       F4211.SDQRLV,
                       F4211.SDCOMM,
                       F4211.SDOTQY,
                       F4211.SDUPRC,
                       F4211.SDAEXP,
                       F4211.SDAOPN,
                       F4211.SDPROV,
                       F4211.SDTPC,
                       F4211.SDAPUM,
                       F4211.SDLPRC,
                       F4211.SDUNCS,
                       F4211.SDECST,
                       F4211.SDCSTO,
                       F4211.SDTCST,
                       F4211.SDINMG,
                       F4211.SDPTC,
                       F4211.SDRYIN,
                       F4211.SDDTBS,
                       F4211.SDTRDC,
                       F4211.SDFUN2,
                       F4211.SDASN,
                       F4211.SDPRGR,
                       F4211.SDCLVL,
                       F4211.SDCADC,
                       F4211.SDKCO,
                       F4211.SDDOC,
                       F4211.SDDCT,
                       F4211.SDODOC,
                       F4211.SDODCT,
                       F4211.SDOKC,
                       F4211.SDPSN,
                       F4211.SDDELN,
                       F4211.SDTAX1,
                       F4211.SDTXA1,
                       F4211.SDEXR1,
                       F4211.SDATXT,
                       F4211.SDPRIO,
                       F4211.SDRESL,
                       F4211.SDBACK,
                       F4211.SDSBAL,
                       F4211.SDAPTS,
                       F4211.SDLOB,
                       F4211.SDEUSE,
                       F4211.SDDTYS,
                       F4211.SDNTR,
                       F4211.SDVEND,
                       F4211.SDCARS,
                       F4211.SDMOT,
                       F4211.SDROUT,
                       F4211.SDSTOP,
                       F4211.SDZON,
                       F4211.SDCNID,
                       F4211.SDFRTH,
                       F4211.SDSHCM,
                       F4211.SDSHCN,
                       F4211.SDSERN,
                       F4211.SDUOM1,
                       F4211.SDPQOR,
                       F4211.SDUOM2,
                       F4211.SDSQOR,
                       F4211.SDUOM4,
                       F4211.SDITWT,
                       F4211.SDWTUM,
                       F4211.SDITVL,
                       F4211.SDVLUM,
                       F4211.SDRPRC,
                       F4211.SDORPR,
                       F4211.SDORP,
                       F4211.SDCMGP,
                       F4211.SDGLC,
                       F4211.SDCTRY,
                       F4211.SDFY,
                       F4211.SDSO01,
                       F4211.SDSO02,
                       F4211.SDSO03,
                       F4211.SDSO04,
                       F4211.SDSO05,
                       F4211.SDSO06,
                       F4211.SDSO07,
                       F4211.SDSO08,
                       F4211.SDSO09,
                       F4211.SDSO10,
                       F4211.SDSO11,
                       F4211.SDSO12,
                       F4211.SDSO13,
                       F4211.SDSO14,
                       F4211.SDSO15,
                       F4211.SDACOM,
                       F4211.SDCMCG,
                       F4211.SDRCD,
                       F4211.SDGRWT,
                       F4211.SDGWUM,
                       F4211.SDSBL,
                       F4211.SDSBLT,
                       F4211.SDLCOD,
                       F4211.SDUPC1,
                       F4211.SDUPC2,
                       F4211.SDUPC3,
                       F4211.SDSWMS,
                       F4211.SDUNCD,
                       F4211.SDCRMD,
                       F4211.SDCRCD,
                       F4211.SDCRR,
                       F4211.SDFPRC,
                       F4211.SDFUP,
                       F4211.SDFEA,
                       F4211.SDFUC,
                       F4211.SDFEC,
                       F4211.SDURCD,
                       F4211.SDURDT,
                       F4211.SDURAT,
                       F4211.SDURAB,
                       F4211.SDURRF,
                       F4211.SDTORG,
                       F4211.SDUSER,
                       F4211.SDPID,
                       F4211.SDJOBN,
                       F4211.SDUPMJ,
                       F4211.SDTDAY,
                       F4211.SDSO16,
                       F4211.SDSO17,
                       F4211.SDSO18,
                       F4211.SDSO19,
                       F4211.SDSO20,
                       F4211.SDIR01,
                       F4211.SDIR02,
                       F4211.SDIR03,
                       F4211.SDIR04,
                       F4211.SDIR05,
                       F4211.SDSOOR,
                       F4211.SDVR03,
                       F4211.SDDEID,
                       F4211.SDPSIG,
                       F4211.SDRLNU,
                       F4211.SDPMDT,
                       F4211.SDRLTM,
                       F4211.SDRLDJ,
                       F4211.SDDRQT,
                       F4211.SDADTM,
                       F4211.SDOPTT,
                       F4211.SDPDTT,
                       F4211.SDPSTM,
                       F4211.SDXDCK,
                       F4211.SDXPTY,
                       F4211.SDDUAL,
                       F4211.SDBSC,
                       F4211.SDCBSC,
                       F4211.SDCORD,
                       F4211.SDDVAN,
                       F4211.SDPEND,
                       F4211.SDRFRV,
                       F4211.SDMCLN,
                       F4211.SDSHPN,
                       F4211.SDRSDT,
                       F4211.SDPRJM,
                       F4211.SDOSEQ,
                       F4211.SDMERL,
                       F4211.SDHOLD,
                       F4211.SDHDBU,
                       F4211.SDDMBU,
                       F4211.SDBCRC,
                       F4211.SDODLN,
                       F4211.SDOPDJ,
                       F4211.SDXKCO,
                       F4211.SDXORN,
                       F4211.SDXCTO,
                       F4211.SDXLLN,
                       F4211.SDXSFX,
                       F4211.SDPOE,
                       F4211.SDPMTO,
                       F4211.SDANBY,
                       F4211.SDPMTN,
                       F4211.SDNUMB,
                       F4211.SDAAID,
                       F4211.SDSPATTN,
                       F4211.SDPRAN8,
                       F4211.SDPRCIDLN,
                       F4211.SDCCIDLN,
                       F4211.SDSHCCIDLN,
                       F4211.SDOPPID,
                       F4211.SDOSTP,
                       F4211.SDUKID,
                       F4211.SDCATNM,
                       F4211.SDALLOC,
                       F4211.SDFULPID,
                       F4211.SDALLSTS,
                       F4211.SDOSCORE,
                       F4211.SDOSCOREO,
                       F4211.SDCMCO,
                       F4211.SDKITID,
                       F4211.SDKITAMTDOM,
                       F4211.SDKITAMTFOR,
                       F4211.SDKITDIRTY,
                       F4211.SDOCITT,
                       F4211.SDOCCARDNO,
                       F4211.SDPMPN,
                       F4211.SDPNS
                FROM   PRODDTA.F4211 F4211
                UNION
                SELECT F42119.SDKCOO,
                       F42119.SDDOCO,
                       F42119.SDDCTO,
                       F42119.SDLNID,
                       F42119.SDSFXO,
                       F42119.SDMCU,
                       F42119.SDCO,
                       F42119.SDOKCO,
                       F42119.SDOORN,
                       F42119.SDOCTO,
                       F42119.SDOGNO,
                       F42119.SDRKCO,
                       F42119.SDRORN,
                       F42119.SDRCTO,
                       F42119.SDRLLN,
                       F42119.SDDMCT,
                       F42119.SDDMCS,
                       F42119.SDAN8,
                       F42119.SDSHAN,
                       F42119.SDPA8,
                       F42119.SDDRQJ,
                       F42119.SDTRDJ,
                       F42119.SDPDDJ,
                       F42119.SDADDJ,
                       F42119.SDIVD,
                       F42119.SDCNDJ,
                       F42119.SDDGL,
                       F42119.SDRSDJ,
                       F42119.SDPEFJ,
                       F42119.SDPPDJ,
                       F42119.SDVR01,
                       F42119.SDVR02,
                       F42119.SDITM,
                       F42119.SDLITM,
                       F42119.SDAITM,
                       F42119.SDLOCN,
                       F42119.SDLOTN,
                       F42119.SDFRGD,
                       F42119.SDTHGD,
                       F42119.SDFRMP,
                       F42119.SDTHRP,
                       F42119.SDEXDP,
                       F42119.SDDSC1,
                       F42119.SDDSC2,
                       F42119.SDLNTY,
                       F42119.SDNXTR,
                       F42119.SDLTTR,
                       F42119.SDEMCU,
                       F42119.SDRLIT,
                       F42119.SDKTLN,
                       F42119.SDCPNT,
                       F42119.SDRKIT,
                       F42119.SDKTP,
                       F42119.SDSRP1,
                       F42119.SDSRP2,
                       F42119.SDSRP3,
                       F42119.SDSRP4,
                       F42119.SDSRP5,
                       F42119.SDPRP1,
                       F42119.SDPRP2,
                       F42119.SDPRP3,
                       F42119.SDPRP4,
                       F42119.SDPRP5,
                       F42119.SDUOM,
                       F42119.SDUORG,
                       F42119.SDSOQS,
                       F42119.SDSOBK,
                       F42119.SDSOCN,
                       F42119.SDSONE,
                       F42119.SDUOPN,
                       F42119.SDQTYT,
                       F42119.SDQRLV,
                       F42119.SDCOMM,
                       F42119.SDOTQY,
                       F42119.SDUPRC,
                       F42119.SDAEXP,
                       F42119.SDAOPN,
                       F42119.SDPROV,
                       F42119.SDTPC,
                       F42119.SDAPUM,
                       F42119.SDLPRC,
                       F42119.SDUNCS,
                       F42119.SDECST,
                       F42119.SDCSTO,
                       F42119.SDTCST,
                       F42119.SDINMG,
                       F42119.SDPTC,
                       F42119.SDRYIN,
                       F42119.SDDTBS,
                       F42119.SDTRDC,
                       F42119.SDFUN2,
                       F42119.SDASN,
                       F42119.SDPRGR,
                       F42119.SDCLVL,
                       F42119.SDCADC,
                       F42119.SDKCO,
                       F42119.SDDOC,
                       F42119.SDDCT,
                       F42119.SDODOC,
                       F42119.SDODCT,
                       F42119.SDOKC,
                       F42119.SDPSN,
                       F42119.SDDELN,
                       F42119.SDTAX1,
                       F42119.SDTXA1,
                       F42119.SDEXR1,
                       F42119.SDATXT,
                       F42119.SDPRIO,
                       F42119.SDRESL,
                       F42119.SDBACK,
                       F42119.SDSBAL,
                       F42119.SDAPTS,
                       F42119.SDLOB,
                       F42119.SDEUSE,
                       F42119.SDDTYS,
                       F42119.SDNTR,
                       F42119.SDVEND,
                       F42119.SDCARS,
                       F42119.SDMOT,
                       F42119.SDROUT,
                       F42119.SDSTOP,
                       F42119.SDZON,
                       F42119.SDCNID,
                       F42119.SDFRTH,
                       F42119.SDSHCM,
                       F42119.SDSHCN,
                       F42119.SDSERN,
                       F42119.SDUOM1,
                       F42119.SDPQOR,
                       F42119.SDUOM2,
                       F42119.SDSQOR,
                       F42119.SDUOM4,
                       F42119.SDITWT,
                       F42119.SDWTUM,
                       F42119.SDITVL,
                       F42119.SDVLUM,
                       F42119.SDRPRC,
                       F42119.SDORPR,
                       F42119.SDORP,
                       F42119.SDCMGP,
                       F42119.SDGLC,
                       F42119.SDCTRY,
                       F42119.SDFY,
                       F42119.SDSO01,
                       F42119.SDSO02,
                       F42119.SDSO03,
                       F42119.SDSO04,
                       F42119.SDSO05,
                       F42119.SDSO06,
                       F42119.SDSO07,
                       F42119.SDSO08,
                       F42119.SDSO09,
                       F42119.SDSO10,
                       F42119.SDSO11,
                       F42119.SDSO12,
                       F42119.SDSO13,
                       F42119.SDSO14,
                       F42119.SDSO15,
                       F42119.SDACOM,
                       F42119.SDCMCG,
                       F42119.SDRCD,
                       F42119.SDGRWT,
                       F42119.SDGWUM,
                       F42119.SDSBL,
                       F42119.SDSBLT,
                       F42119.SDLCOD,
                       F42119.SDUPC1,
                       F42119.SDUPC2,
                       F42119.SDUPC3,
                       F42119.SDSWMS,
                       F42119.SDUNCD,
                       F42119.SDCRMD,
                       F42119.SDCRCD,
                       F42119.SDCRR,
                       F42119.SDFPRC,
                       F42119.SDFUP,
                       F42119.SDFEA,
                       F42119.SDFUC,
                       F42119.SDFEC,
                       F42119.SDURCD,
                       F42119.SDURDT,
                       F42119.SDURAT,
                       F42119.SDURAB,
                       F42119.SDURRF,
                       F42119.SDTORG,
                       F42119.SDUSER,
                       F42119.SDPID,
                       F42119.SDJOBN,
                       F42119.SDUPMJ,
                       F42119.SDTDAY,
                       F42119.SDSO16,
                       F42119.SDSO17,
                       F42119.SDSO18,
                       F42119.SDSO19,
                       F42119.SDSO20,
                       F42119.SDIR01,
                       F42119.SDIR02,
                       F42119.SDIR03,
                       F42119.SDIR04,
                       F42119.SDIR05,
                       F42119.SDSOOR,
                       F42119.SDVR03,
                       F42119.SDDEID,
                       F42119.SDPSIG,
                       F42119.SDRLNU,
                       F42119.SDPMDT,
                       F42119.SDRLTM,
                       F42119.SDRLDJ,
                       F42119.SDDRQT,
                       F42119.SDADTM,
                       F42119.SDOPTT,
                       F42119.SDPDTT,
                       F42119.SDPSTM,
                       F42119.SDXDCK,
                       F42119.SDXPTY,
                       F42119.SDDUAL,
                       F42119.SDBSC,
                       F42119.SDCBSC,
                       F42119.SDCORD,
                       F42119.SDDVAN,
                       F42119.SDPEND,
                       F42119.SDRFRV,
                       F42119.SDMCLN,
                       F42119.SDSHPN,
                       F42119.SDRSDT,
                       F42119.SDPRJM,
                       F42119.SDOSEQ,
                       F42119.SDMERL,
                       F42119.SDHOLD,
                       F42119.SDHDBU,
                       F42119.SDDMBU,
                       F42119.SDBCRC,
                       F42119.SDODLN,
                       F42119.SDOPDJ,
                       F42119.SDXKCO,
                       F42119.SDXORN,
                       F42119.SDXCTO,
                       F42119.SDXLLN,
                       F42119.SDXSFX,
                       F42119.SDPOE,
                       F42119.SDPMTO,
                       F42119.SDANBY,
                       F42119.SDPMTN,
                       F42119.SDNUMB,
                       F42119.SDAAID,
                       F42119.SDSPATTN,
                       F42119.SDPRAN8,
                       F42119.SDPRCIDLN,
                       F42119.SDCCIDLN,
                       F42119.SDSHCCIDLN,
                       F42119.SDOPPID,
                       F42119.SDOSTP,
                       F42119.SDUKID,
                       F42119.SDCATNM,
                       F42119.SDALLOC,
                       F42119.SDFULPID,
                       F42119.SDALLSTS,
                       F42119.SDOSCORE,
                       F42119.SDOSCOREO,
                       F42119.SDCMCO,
                       F42119.SDKITID,
                       F42119.SDKITAMTDOM,
                       F42119.SDKITAMTFOR,
                       F42119.SDKITDIRTY,
                       F42119.SDOCITT,
                       F42119.SDOCCARDNO,
                       F42119.SDPMPN,
                       F42119.SDPNS
                FROM   PRODDTA.F42119 F42119) F4211
               /*LEFT JOIN dwtemp7BA0DC5CBD3D33_jds CO_F4211_SDCO
                 ON F4211.SDCO = CO_F4211_SDCO.CO */
               LEFT JOIN PRODDTA.F03B11 F03B11
                 ON ( ( F4211.SDDOC = F03B11.RPDOC )
                      AND ( F4211.SDDCT = F03B11.RPDCT ) )
                    AND ( F4211.SDKCO = F03B11.RPKCO )
               LEFT JOIN PRODDTA.F03012 F03012
                 ON ( F4211.SDAN8 = F03012.AIAN8 )
                    AND ( F4211.SDKCOO = F03012.AICO )
               LEFT JOIN PRODDTA.F0101 F0101_2
                 ON F03012.AICMC2 = F0101_2.ABAN8
               LEFT JOIN PRODDTA.F0101 F0101_3
                 ON F03012.AICMC1 = F0101_3.ABAN8
               LEFT JOIN PRODDTA.F4201 F4201
                 ON ( ( F4211.SDDOCO = F4201.SHDOCO )
                      AND ( F4211.SDDCTO = F4201.SHDCTO ) )
                    AND ( F4211.SDKCOO = F4201.SHKCOO )
               LEFT JOIN PRODDTA.F0111 F0111_2
                 ON F4201.SHCARS = F0111_2.WWAN8
               LEFT JOIN (select shan,
                                 an8,
                                 srcmc1,
                                 srcmc2
                          from   (select shan,
                                         an8,
                                         srcmc1,
                                         srcmc2,
                                         row_number() over (partition by shan, an8 order by rank) seq
                                  from   (select 1      rank,
                                                 srshan shan,
                                                 0      an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010
                                          where  srshan <> 0
                                          union
                                          select 2     rank,
                                                 0     shan,
                                                 sran8 an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010
                                          where  sran8 <> 0
                                                 and srshan = 0
                                          union
                                          select 3     rank,
                                                 aban8 SHAN,
                                                 0     an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010 a
                                                 join (select aban8,
                                                              abac25,
                                                              aladds,
                                                              alcty1,
                                                              aiac04
                                                       from   proddta.f0101 a
                                                              join proddta.f0116 b
                                                                on a.aban8 = b.alan8
                                                              join proddta.f0006 c
                                                                on a.abmcu = c.mcmcu
                                                              join proddta.f03012 d
                                                                on c.mcco = d.aico
                                                                   and a.aban8 = d.aian8
                                                       where  mcco in ( '01940', '10340' )) b
                                                   on sraa10 = abac25
                                                      and srcoun = aladds
                                                      and srcty1 = alcty1
                                                      and srac04 = aiac04
                                          where  sraa10 <> '          '
                                                 and srcoun <> '                         '
                                                 and srcty1 <> '                         '
                                                 and srac04 <> '   '
                                          union
                                          select 4     rank,
                                                 aban8 SHAN,
                                                 0     an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010 a
                                                 join (select aban8,
                                                              abac25,
                                                              aladds,
                                                              alcty1,
                                                              aiac04
                                                       from   proddta.f0101 a
                                                              join proddta.f0116 b
                                                                on a.aban8 = b.alan8
                                                              join proddta.f0006 c
                                                                on a.abmcu = c.mcmcu
                                                              join proddta.f03012 d
                                                                on c.mcco = d.aico
                                                                   and a.aban8 = d.aian8
                                                       where  mcco in ( '01940', '10340' )) b
                                                   on sraa10 = abac25
                                                      and srcoun = aladds
                                                      and srac04 = aiac04
                                          where  sraa10 <> '          '
                                                 and srcoun <> '                         '
                                                 and srcty1 = '                         '
                                                 and srac04 <> '   '
                                          union
                                          select 5     rank,
                                                 aban8 SHAN,
                                                 0     an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010 a
                                                 join (select aban8,
                                                              abac25,
                                                              aladds,
                                                              alcty1,
                                                              aiac04
                                                       from   proddta.f0101 a
                                                              join proddta.f0116 b
                                                                on a.aban8 = b.alan8
                                                              join proddta.f0006 c
                                                                on a.abmcu = c.mcmcu
                                                              join proddta.f03012 d
                                                                on c.mcco = d.aico
                                                                   and a.aban8 = d.aian8
                                                       where  mcco in ( '01940', '10340' )) b
                                                   on sraa10 = abac25
                                                      and srac04 = aiac04
                                          where  sraa10 <> '          '
                                                 and srcoun = '                         '
                                                 and srcty1 = '                         '
                                                 and srac04 <> '   ')
                                  where  srefdj > to_number(to_char(sysdate, 'YYYYDDD')) - 1900000)
                          where  seq = 1) VF5542010LINK_ITA40383f94
                 ON ( F4211.SDAN8 = VF5542010LINK_ITA40383f94.AN8 )
                    AND ( VF5542010LINK_ITA40383f94.SHAN = 0 )
               LEFT JOIN (select shan,
                                 an8,
                                 srcmc1,
                                 srcmc2
                          from   (select shan,
                                         an8,
                                         srcmc1,
                                         srcmc2,
                                         row_number() over (partition by shan, an8 order by rank) seq
                                  from   (select 1      rank,
                                                 srshan shan,
                                                 0      an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010
                                          where  srshan <> 0
                                          union
                                          select 2     rank,
                                                 0     shan,
                                                 sran8 an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010
                                          where  sran8 <> 0
                                                 and srshan = 0
                                          union
                                          select 3     rank,
                                                 aban8 SHAN,
                                                 0     an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010 a
                                                 join (select aban8,
                                                              abac25,
                                                              aladds,
                                                              alcty1,
                                                              aiac04
                                                       from   proddta.f0101 a
                                                              join proddta.f0116 b
                                                                on a.aban8 = b.alan8
                                                              join proddta.f0006 c
                                                                on a.abmcu = c.mcmcu
                                                              join proddta.f03012 d
                                                                on c.mcco = d.aico
                                                                   and a.aban8 = d.aian8
                                                       where  mcco in ( '01940', '10340' )) b
                                                   on sraa10 = abac25
                                                      and srcoun = aladds
                                                      and srcty1 = alcty1
                                                      and srac04 = aiac04
                                          where  sraa10 <> '          '
                                                 and srcoun <> '                         '
                                                 and srcty1 <> '                         '
                                                 and srac04 <> '   '
                                          union
                                          select 4     rank,
                                                 aban8 SHAN,
                                                 0     an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010 a
                                                 join (select aban8,
                                                              abac25,
                                                              aladds,
                                                              alcty1,
                                                              aiac04
                                                       from   proddta.f0101 a
                                                              join proddta.f0116 b
                                                                on a.aban8 = b.alan8
                                                              join proddta.f0006 c
                                                                on a.abmcu = c.mcmcu
                                                              join proddta.f03012 d
                                                                on c.mcco = d.aico
                                                                   and a.aban8 = d.aian8
                                                       where  mcco in ( '01940', '10340' )) b
                                                   on sraa10 = abac25
                                                      and srcoun = aladds
                                                      and srac04 = aiac04
                                          where  sraa10 <> '          '
                                                 and srcoun <> '                         '
                                                 and srcty1 = '                         '
                                                 and srac04 <> '   '
                                          union
                                          select 5     rank,
                                                 aban8 SHAN,
                                                 0     an8,
                                                 srcmc1,
                                                 srcmc2,
                                                 sreftj,
                                                 srefdj
                                          from   proddta.f5542010 a
                                                 join (select aban8,
                                                              abac25,
                                                              aladds,
                                                              alcty1,
                                                              aiac04
                                                       from   proddta.f0101 a
                                                              join proddta.f0116 b
                                                                on a.aban8 = b.alan8
                                                              join proddta.f0006 c
                                                                on a.abmcu = c.mcmcu
                                                              join proddta.f03012 d
                                                                on c.mcco = d.aico
                                                                   and a.aban8 = d.aian8
                                                       where  mcco in ( '01940', '10340' )) b
                                                   on sraa10 = abac25
                                                      and srac04 = aiac04
                                          where  sraa10 <> '          '
                                                 and srcoun = '                         '
                                                 and srcty1 = '                         '
                                                 and srac04 <> '   ')
                                  where  srefdj > to_number(to_char(sysdate, 'YYYYDDD')) - 1900000)
                          where  seq = 1) VF5542010LINK_ITAae9c6ce4
                 ON ( F4211.SDSHAN = VF5542010LINK_ITAae9c6ce4.SHAN )
                    AND ( VF5542010LINK_ITAae9c6ce4.AN8 = 0 )
               LEFT JOIN PRODDTA.F0111 F0111_5
                 ON VF5542010LINK_ITA40383f94.SRCMC2 = F0111_5.WWAN8
               LEFT JOIN PRODDTA.F0111 F0111_6
                 ON VF5542010LINK_ITAae9c6ce4.SRCMC2 = F0111_6.WWAN8
               LEFT JOIN PRODDTA.F0111 F0111
                 ON F4211.SDAN8 = F0111.WWAN8
               LEFT JOIN PRODDTA.F574205 F574205
                 ON ( ( F4211.SDKCOO = F574205.SNKCOO )
                      AND ( F4211.SDDCTO = F574205.SNDCTO ) )
                    AND ( F4211.SDPSN = F574205.SNPSN )
               LEFT JOIN PRODDTA.F4102 F4102
                 ON ( F4211.SDITM = F4102.IBITM )
                    AND ( F4211.SDMCU = F4102.IBMCU )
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
                          From   prodctl.F0005) V_F0005
                 ON ( ( F4102.IBSRP1 = SUBSTR(TO_CHAR(RTRIM(LTRIM(V_F0005.DRKY)))
                                               || N'   ', 1, 3) )
                      AND ( V_F0005.DRSY = N'41  ' ) )
                    AND ( V_F0005.DRRT = N'S1' )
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
                 ON ( ( SUBSTR(N'   '
                                || TO_CHAR(RTRIM(LTRIM(F4102.IBSRP2))), LENGTH(TO_CHAR(RTRIM(LTRIM(F4102.IBSRP2)))) + 1, 3) = V_F0005_1.DRKY )
                      AND ( V_F0005_1.DRSY = N'41  ' ) )
                    AND ( V_F0005_1.DRRT = N'S2' )
               LEFT JOIN PRODDTA.F0116 F0116
                 ON F4211.SDAN8 = F0116.ALAN8
               LEFT JOIN PRODDTA.F0101 F0101
                 ON F4211.SDAN8 = F0101.ABAN8
               LEFT JOIN PRODDTA.F0111 F0111_1
                 ON F4211.SDSHAN = F0111_1.WWAN8
               LEFT JOIN PRODDTA.F0116 F0116_1
                 ON F4211.SDSHAN = F0116_1.ALAN8
               LEFT JOIN PRODDTA.F0101 F0101_1
                 ON F4211.SDSHAN = F0101_1.ABAN8
        WHERE  (( (( (( F4211.SDKCOO IN ( N'01940' )  )) 
                           /*AND (( F4211.SDDCTO IN ( N'SX' ) )) */
						AND ( F03B11.RPFY IN (to_char(sysdate, 'YY'), to_char(add_months(sysdate, -12), 'YY')) )
						AND (( F03B11.RPPN IN ( 1,2,3,4,5,6,7,8,9,10,11,12 ) ))
					 AND F0116.ALCTR IN ('IT')
					 AND F0116_1.ALCTR  IN ('IT')
					))
                ))
             /*  AND ( CASE
                       WHEN VF5542010LINK_ITA40383f94.SRCMC2 IS NULL THEN VF5542010LINK_ITAae9c6ce4.SRCMC2
                       ELSE VF5542010LINK_ITA40383f94.SRCMC2
                     END = N'389230' ) */
                     ) RawF4211
GROUP  BY RawF4211.XF03B11_RPFY,
          RawF4211.XF03B11_RPPN,
          RawF4211.XF03012_AICMC2,
          RawF4211.XF0101_2_ABALPH,
          RawF4211.XF03012_AICMC1,
          RawF4211.XF0101_3_ABALPH,
          RawF4211.XF4201_SHCARS,
          RawF4211.XF0111_2_WWMLNM,
          RawF4211.XID_CUSTOM_8175d9dc2e6f50,
          RawF4211.XID_CUSTOM_8144f2f89f3b9d,
          RawF4211.XVF5542010LINK_IT6faad927,
          RawF4211.XF03012_AICPGP,
          RawF4211.XF03012_AIAC01,
          RawF4211.XF03012_AIAC04,
          RawF4211.XF03012_AIAC15,
          RawF4211.XF4211_SDAN8,
          RawF4211.XF0111_WWMLNM,
          RawF4211.XF4211_SDLITM,
          RawF4211.XF4211_SDDSC1,
          RawF4211.XF4211_SDKCOO,
          RawF4211.XC_F4211_SDDCTO,
          RawF4211.XF4211_SDDCTO,
          RawF4211.XF4211_SDDOCO,
          RawF4211.XF4211_SDLNID,
          RawF4211.XF4211_SDOORN,
          RawF4211.XF4211_SDVR01,
          RawF4211.XF574205_SNZ57DDT,
          RawF4211.XF03B11_RPICU,
          RawF4211.XC_F4211_SDPTC,
          RawF4211.XF4211_SDPTC,
          RawF4211.XF03012_AIRYIN,
          RawF4211.XF4211_SDDGL,
          RawF4211.XV_F0005_DRDL01,
          RawF4211.XV_F0005_1_DRDL01,
          RawF4211.XID_CUSTOM_8d1f34f84c620f,
          RawF4211.XC_F4211_SDRCD,
          RawF4211.XF4211_SDRCD,
          RawF4211.XC_F4201_SHHOLD,
          RawF4211.XF4201_SHHOLD,
          RawF4211.XF4211_SDTRDJ,
          RawF4211.XF4211_SDIVD,
          RawF4211.XF4211_SDADDJ,
          RawF4211.XF4211_SDDCT,
          RawF4211.XF4211_SDDOC,
          RawF4211.XF4211_SDPSN,
          RawF4211.XF4211_SDLOTN,
          RawF4211.XC_F4211_SDLTTR,
          RawF4211.XF4211_SDLTTR,
          RawF4211.XC_F4211_SDNXTR,
          RawF4211.XF4211_SDNXTR,
          RawF4211.XF0116_ALCTR,
          RawF4211.XF0101_ABAC25,
          RawF4211.XF0116_ALCOUN,
          RawF4211.XF0116_ALCTY1,
          RawF4211.XID_CUSTOM_8d2105224f6773,
          RawF4211.XF0101_ABAC11,
          RawF4211.XF4211_SDSHAN,
          RawF4211.XF0111_1_WWMLNM,
          RawF4211.XF0116_1_ALCTR,
          RawF4211.XF0101_1_ABAC25,
          RawF4211.XF0116_1_ALCOUN,
          RawF4211.XF0116_1_ALCTY1,
          RawF4211.XF0116_1_ALADDZ,
          RawF4211.XID_CUSTOM_8d212cd12ad51e,
          RawF4211.XF4211_SDCRCD,
          RawF4211.XF0101_1_ABTAX,
          RawF4211.XID_CUSTOM_8d1fa08c669769,
          RawF4211.XF4211_SDUPRC,
          RawF4211.XF4211_SDUNCS,
          RawF4211.XF4211_SDSO08,
          RawF4211.XF4211_SDUPC1,
          RawF4211.XF4211_SDURCD,
          RawF4211.XF0116_ALADD1,
          RawF4211.XF0116_1_ALADD1,
          RawF4211.XF0116_ALADD2,
          RawF4211.XF0116_1_ALADD2,
          RawF4211.XF0116_ALADD3,
          RawF4211.XF0116_1_ALADD3,
          RawF4211.XF0116_ALADD4,
          RawF4211.XF0116_1_ALADD4
ORDER  BY C_F4211_Order_Type ASC,
          Document_Order_No_Invoice ASC,
          Line_Number ASC,
          C_F4211_StatusCodeLast ASC,
          C_F4211_StatusCodeNext ASC,
          DATE_FOR_G_L_AND_VOUCHER ASC,
          Address_Number ASC,
          F4211_2nd_Item_Number ASC,
          Carrier_Number ASC,
          F0111_2_Name_Mailing ASC,
          Customer_Price_Group ASC,
          CategoryCodeAddressBook01 ASC,
          CategoryCodeAddressBook04 ASC,
          F0111_Name_Mailing ASC,
          F4211_Description ASC,
          Order_Company_Order_Number ASC,
          Original_Order_Number ASC,
          Reference ASC,
          Batch_Number ASC,
          Date_Order_Transaction ASC,
          C_F4211_PaymentTermsCode ASC,
          C_F4211_Reason_Code ASC,
          C_F4201_Hold_Orders_Code ASC,
          Date_Invoice ASC,
          Date_Actual_Ship_Date ASC,
          C_F4211_Order_Type ASC,
          Document_Voucher_Invoice ASC,
          Pick_Slip_Number ASC,
          Lot_Serial_Number ASC,
          F0116_Country ASC,
          F0101_CategoryCodeAddrBook25 ASC,
          F0116_County ASC,
          F0116_City ASC,
          F0116_Address_Line_2 ASC,
          Sales_Region ASC,
          Address_Number_Ship_To ASC,
          F0111_1_Name_Mailing ASC,
          F0116_1_Country ASC,
          F0101_1_CategoryCodeAddrBook25 ASC,
          F0116_1_County ASC,
          F0116_1_City ASC,
          Postal_Code ASC,
          Currency_Code_From ASC,
          Amount_Price_per_Unit ASC,
          Amount_Unit_Cost ASC,
          F0116_1_Address_Line_2 ASC,
          F574205_SNZ57DDT ASC,
          V_F0005_Description ASC,
          V_F0005_1_Description ASC,
          Price_Adjust_Line_Indicator ASC,
          Price_Code_1 ASC,
          User_Reserved_Code ASC,
          Address_Line_1 ASC,
          F0116_1_Address_Line_1 ASC,
          F0116_Address_Line_3 ASC,
          F0116_1_Address_Line_3 ASC,
          F0116_Address_Line_4 ASC,
          F0116_1_Address_Line_4 ASC,
          Fiscal_Year ASC,
          PeriodNumberGeneralLedger ASC,
          CategoryCodeAddressBook15 ASC,
          Payment_Instrument ASC,
          Tax_ID ASC,
          Commission_Code_2 ASC,
          F0101_2_Name_alpha ASC,
          Commission_Code_1 ASC,
          F0101_3_Name_alpha ASC,
          VF5542010LINK_ITAa1d3b61b ASC,
          ID_CUSTOM_8175d9dd6140c50 ASC,
          ID_CUSTOM_8144f2441be0951 ASC,
          ID_CUSTOM_8d1f3414bbd9a3b ASC,
          ID_CUSTOM_8d2105924b29b37 ASC,
          ID_CUSTOM_8d212c64ad66f1e ASC,
          ID_CUSTOM_8d1fa0d7b3d3dbd ASC
