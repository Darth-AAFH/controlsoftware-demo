import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

/** Three synthetic stations, including a failed backup followed by a recovery. */
public class StationAgent {
    public static void main(String[] args) throws Exception {
        URI base = URI.create(args.length == 0 ? "http://127.0.0.1:8000" : args[0]);
        HttpClient client = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(5)).build();
        String[][] reports = {
            {"DEMO-BENCH-A", "1", "DEMO-OPTICAL", "1.0", "ok"},
            {"DEMO-BENCH-B", "1", "DEMO-CIRCUIT", "2.0", "failed"},
            {"DEMO-BENCH-B", "2", "DEMO-CIRCUIT", "2.1", "ok"},
            {"DEMO-BENCH-C", "1", "DEMO-OPTICAL", "1.1", "failed"}
        };
        for (String[] r : reports) {
            String body = """
                {"station":"%s","seq":%s,"program":"%s","version":"%s","backup":"%s"}
                """.formatted(r[0], r[1], r[2], r[3], r[4]);
            HttpRequest request = HttpRequest.newBuilder(base.resolve("/reports"))
                .timeout(Duration.ofSeconds(10)).header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body)).build();
            HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 201 && response.statusCode() != 200) {
                throw new IllegalStateException("API rejected report: " + response.statusCode() + " " + response.body());
            }
            System.out.println(response.statusCode() + " " + response.body());
        }
    }
}
