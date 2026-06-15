package dev.vic.pub;

import java.time.format.DateTimeFormatter;
import java.util.List;

/** Minimal RSS 2.0 serializer for a vendor's public findings feed. */
final class RssWriter {

    private RssWriter() {}

    static String feed(String vendorName, List<PublicFinding> findings) {
        StringBuilder sb = new StringBuilder();
        sb.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n");
        sb.append("<rss version=\"2.0\"><channel>");
        sb.append("<title>").append(escape(vendorName))
                .append(" — verified API findings</title>");
        sb.append("<description>Docs-vs-reality findings for ").append(escape(vendorName))
                .append("</description>");
        for (PublicFinding f : findings) {
            String title = f.getEndpointMethod() + " " + f.getEndpointPath()
                    + " — " + (f.getSeverity() == null ? "INFO" : f.getSeverity());
            sb.append("<item>");
            sb.append("<title>").append(escape(title)).append("</title>");
            sb.append("<guid isPermaLink=\"false\">").append(f.getId()).append("</guid>");
            sb.append("<description>").append(escape(summary(f))).append("</description>");
            if (f.getPublishedAt() != null) {
                sb.append("<pubDate>")
                        .append(f.getPublishedAt().format(DateTimeFormatter.RFC_1123_DATE_TIME))
                        .append("</pubDate>");
            }
            sb.append("</item>");
        }
        sb.append("</channel></rss>");
        return sb.toString();
    }

    private static String summary(PublicFinding f) {
        return "Docs: " + nullToEmpty(f.getRedactedClaimDocs())
                + " | Reality: " + nullToEmpty(f.getRedactedObservedReality());
    }

    private static String nullToEmpty(String s) {
        return s == null ? "" : s;
    }

    private static String escape(String s) {
        if (s == null) {
            return "";
        }
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                .replace("\"", "&quot;");
    }
}
