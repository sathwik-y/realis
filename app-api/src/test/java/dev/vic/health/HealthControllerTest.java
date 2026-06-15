package dev.vic.health;

import static org.assertj.core.api.Assertions.assertThat;

import dev.vic.config.AppProperties;
import org.junit.jupiter.api.Test;

class HealthControllerTest {

    @Test
    void healthReturnsOkWithAppName() {
        AppProperties props = new AppProperties("TestApp", "", "", null, null, null);
        var body = new HealthController(props).health();
        assertThat(body)
                .containsEntry("status", "ok")
                .containsEntry("service", "app-api")
                .containsEntry("app", "TestApp");
    }
}
