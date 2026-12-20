<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:output method="xml" omit-xml-declaration="yes"/>
  <xsl:template match="/SAPInvoice">
    <CanonicalInvoice>
      <InvoiceId><xsl:value-of select="DocumentNumber"/></InvoiceId>
      <CustomerId><xsl:value-of select="SoldToParty"/></CustomerId>
      <Currency><xsl:value-of select="CurrencyCode"/></Currency>
      <Amount><xsl:value-of select="NetAmount"/></Amount>
    </CanonicalInvoice>
  </xsl:template>
</xsl:stylesheet>
