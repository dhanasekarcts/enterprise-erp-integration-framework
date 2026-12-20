<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:output method="xml" omit-xml-declaration="yes"/>
  <xsl:template match="/InforInvoice">
    <CanonicalInvoice>
      <InvoiceId><xsl:value-of select="InvoiceNumber"/></InvoiceId>
      <CustomerId><xsl:value-of select="BusinessPartner"/></CustomerId>
      <Currency><xsl:value-of select="Currency"/></Currency>
      <Amount><xsl:value-of select="InvoiceAmount"/></Amount>
    </CanonicalInvoice>
  </xsl:template>
</xsl:stylesheet>
