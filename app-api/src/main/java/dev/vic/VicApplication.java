package dev.vic;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class VicApplication {
    public static void main(String[] args) {
        SpringApplication.run(VicApplication.class, args);
    }
}
