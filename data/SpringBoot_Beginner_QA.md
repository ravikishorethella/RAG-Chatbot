# Spring Boot — Beginner Q&A

**Goal:** Understand Spring Boot basics, dependency injection, and first REST API. After this level you should create a simple Spring Boot application.

---

## Q1. What is Spring Boot and how does it differ from the Spring Framework?

**Spring Framework** is a comprehensive Java framework providing DI, AOP, MVC, data access, etc. — but requires extensive XML or Java configuration.

**Spring Boot** is an opinionated layer on top of Spring that provides:
- **Auto-configuration** — detects classpath dependencies and configures beans automatically (e.g., if `spring-boot-starter-web` is on the classpath, it auto-configures a `DispatcherServlet`).
- **Starter POMs** — curated dependency groups (e.g., `spring-boot-starter-data-jpa` pulls in Hibernate, JPA API, JDBC).
- **Embedded server** — Tomcat/Jetty/Undertow bundled — run as a plain JAR with `java -jar`.
- **Actuator** — production-ready endpoints (/health, /metrics) out of the box.

| Feature | Spring Framework | Spring Boot |
|---|---|---|
| Configuration | Explicit (XML/Java) | Auto-configured |
| Server | External WAR deploy | Embedded Tomcat |
| Dependency mgmt | Manual | Starter POMs |
| Startup time | Slower (more config) | Faster via defaults |

---

## Q2. What is the Spring IoC Container and bean lifecycle?

The **IoC (Inversion of Control) container** manages object creation and dependency wiring. You declare *what* you need; the container decides *how* to create it.

**Bean lifecycle phases:**
1. Container reads configuration (annotations / XML).
2. Instantiate bean.
3. Inject dependencies.
4. Call `@PostConstruct` method (if any).
5. Bean is ready for use.
6. On shutdown: call `@PreDestroy` method.

```java
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class DataLoader {

    @PostConstruct
    public void init() {
        System.out.println("Bean initialized — load seed data here");
    }

    @PreDestroy
    public void cleanup() {
        System.out.println("Bean destroyed — release resources here");
    }
}
```

**Bean scopes:**
- `@Scope("singleton")` (default) — one instance per container.
- `@Scope("prototype")` — new instance per injection point.
- `@RequestScope` / `@SessionScope` — web-only.

---

## Q3. What is Dependency Injection and which style is preferred?

DI is when the container *injects* dependencies into a class rather than the class constructing them itself.

```java
import org.springframework.stereotype.Service;
import org.springframework.beans.factory.annotation.Autowired;

// ✅ Constructor injection — PREFERRED
@Service
public class ProductService {
    private final ProductRepository repo;  // final → immutable after construction

    // @Autowired optional when only one constructor exists (Spring 4.3+)
    public ProductService(ProductRepository repo) {
        this.repo = repo;
    }
}

// ⚠️  Setter injection — useful for optional dependencies
@Service
public class NotificationService {
    private EmailClient emailClient;

    @Autowired(required = false)
    public void setEmailClient(EmailClient emailClient) {
        this.emailClient = emailClient;
    }
}

// ❌ Field injection — avoid (breaks testability, hides dependencies)
@Service
public class BadService {
    @Autowired
    private ProductRepository repo;   // can't use without Spring container in tests
}
```

**Why constructor injection is preferred:**
1. Dependencies are explicit and documented.
2. `final` fields prevent null references.
3. Easily testable — just `new ProductService(mockRepo)`.
4. Prevents circular dependencies at startup.

---

## Q4. What does `@SpringBootApplication` do?

```java
@SpringBootApplication   // = @Configuration + @EnableAutoConfiguration + @ComponentScan
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

- `@Configuration` — marks class as a source of bean definitions.
- `@EnableAutoConfiguration` — triggers auto-configuration based on the classpath.
- `@ComponentScan` — scans the package (and sub-packages) for `@Component`, `@Service`, `@Repository`, `@Controller` beans.

**Stereotype annotations:**
| Annotation | Layer | Notes |
|---|---|---|
| `@Component` | Generic | Base annotation for all beans |
| `@Service` | Business logic | Semantic — no extra behaviour |
| `@Repository` | Data access | Translates SQL exceptions to Spring exceptions |
| `@Controller` | Web MVC | Returns view names |
| `@RestController` | REST API | `@Controller` + `@ResponseBody` |

---

## Q5. How do you create a REST controller in Spring Boot?

```java
package com.example.demo.product;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.util.List;

@RestController
@RequestMapping("/api/products")
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    // GET /api/products
    @GetMapping
    public List<Product> getAllProducts() {
        return service.findAll();
    }

    // GET /api/products/1
    @GetMapping("/{id}")
    public ResponseEntity<Product> getProduct(@PathVariable Long id) {
        return service.findById(id)
                .map(ResponseEntity::ok)                  // 200 OK
                .orElse(ResponseEntity.notFound().build()); // 404
    }

    // POST /api/products
    @PostMapping
    public ResponseEntity<Product> createProduct(@RequestBody @Valid ProductRequest req) {
        Product saved = service.create(req);
        URI location = URI.create("/api/products/" + saved.getId());
        return ResponseEntity.created(location).body(saved);  // 201 Created
    }

    // DELETE /api/products/1
    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteProduct(@PathVariable Long id) {
        service.delete(id);
        return ResponseEntity.noContent().build();  // 204
    }
}
```

---

## Q6. How does `application.properties` / `application.yml` work?

**application.yml** (preferred for readability):
```yaml
spring:
  application:
    name: product-service
  datasource:
    url: jdbc:postgresql://localhost:5432/products_db
    username: ${DB_USER:postgres}      # env var with fallback
    password: ${DB_PASS:secret}
  jpa:
    hibernate:
      ddl-auto: validate               # validate schema; use 'create-drop' for dev
    show-sql: false

server:
  port: 8080
  servlet:
    context-path: /

# Custom properties
app:
  jwt:
    secret: ${JWT_SECRET}
    expiry-ms: 3600000
```

**Inject custom properties:**
```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class JwtConfig {
    @Value("${app.jwt.secret}")
    private String secret;

    @Value("${app.jwt.expiry-ms}")
    private long expiryMs;
}
```

Or use `@ConfigurationProperties` for groups of related properties:
```java
@ConfigurationProperties(prefix = "app.jwt")
@Component
public record JwtProperties(String secret, long expiryMs) {}
```

---

## Q7. What is the difference between Maven and Gradle project structure?

**Maven (pom.xml):**
```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.3.0</version>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

**Gradle (build.gradle.kts):**
```kotlin
plugins {
    id("org.springframework.boot") version "3.3.0"
    id("io.spring.dependency-management") version "1.1.5"
    kotlin("jvm") version "1.9.24"
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    runtimeOnly("org.postgresql:postgresql")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

**Standard project layout:**
```
src/
  main/
    java/com/example/demo/
      Application.java
      product/
        Product.java          # entity
        ProductController.java
        ProductService.java
        ProductRepository.java
    resources/
      application.yml
  test/
    java/com/example/demo/
      product/
        ProductControllerTest.java
```

---

## Challenges

### Challenge 1 — CRUD REST API with 404 handling

```java
// Product.java
@Entity
@Table(name = "products")
public class Product {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank
    private String name;

    @Positive
    private Double price;

    // constructors, getters, setters
}

// ProductRepository.java
public interface ProductRepository extends JpaRepository<Product, Long> {}

// ProductService.java
@Service
public class ProductService {
    private final ProductRepository repo;
    public ProductService(ProductRepository repo) { this.repo = repo; }

    public Product findById(Long id) {
        return repo.findById(id)
                   .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND,
                                                                  "Product not found: " + id));
    }
    public Product create(Product p) { return repo.save(p); }
    public void delete(Long id)    { repo.deleteById(id); }
}
```

### Challenge 2 — Validation with `@Valid @NotBlank`

```java
// ProductRequest.java (DTO)
public record ProductRequest(
    @NotBlank(message = "Name is required")
    String name,

    @NotNull @Positive(message = "Price must be positive")
    Double price
) {}

// Controller method
@PostMapping
public ResponseEntity<Product> create(@RequestBody @Valid ProductRequest req) {
    ...
}

// Global validation error handler
@RestControllerAdvice
public class GlobalExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, String>> handleValidation(
            MethodArgumentNotValidException ex) {
        Map<String, String> errors = new HashMap<>();
        ex.getBindingResult().getFieldErrors()
          .forEach(fe -> errors.put(fe.getField(), fe.getDefaultMessage()));
        return ResponseEntity.badRequest().body(errors);
    }
}
```
