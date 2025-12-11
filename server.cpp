#include <iostream>
#include <string>
#include <vector>
#include <memory>
#include <sstream>
#include <iomanip>
#include <fstream>
#include <algorithm>
#include <thread>
#include <mutex>
#include <ctime>

// --- Кросплатформне налаштування сокетів ---
// Цей блок дозволяє коду компілюватися і на Windows, і на Linux/macOS.
#ifdef _WIN32
    #include <winsock2.h>
    #include <ws2tcpip.h>
    #pragma comment(lib, "ws2_32.lib") // Підключення бібліотеки сокетів для Windows
    typedef int socklen_t;
#else
    #include <sys/socket.h>
    #include <netinet/in.h>
    #include <unistd.h>
    #include <cstring>
    #define INVALID_SOCKET -1
    #define SOCKET_ERROR -1
    #define closesocket close
    typedef int SOCKET;
    typedef struct sockaddr_in SOCKADDR_IN;
    typedef struct sockaddr SOCKADDR;
#endif

// Конфігурація сервера
#define PORT 8080               // Порт, який слухає сервер
#define BUFFER_SIZE 8192        // Розмір буфера для прийому даних (8 КБ)
#define DB_FILE "smart_estate_db.txt" // Файл для збереження бази даних
#define LOG_FILE "server_log.txt"     // Файл для запису логів

// Глобальні м'ютекси для потокобезпеки (Thread Safety)
// Вони запобігають одночасному доступу до спільних ресурсів з різних потоків.
std::mutex db_mutex;   // Захищає базу даних (вектор угод і файл)
std::mutex log_mutex;  // Захищає файл логів і консоль

// ==========================================
// 1. LOGGER (Система логування)
// Патерн: Singleton / Static Utility Class
// ==========================================
class SystemLogger {
public:
    // Метод для запису події в консоль та файл
    static void log(const std::string& action) {
        // Блокуємо м'ютекс, щоб два потоки не писали в лог одночасно
        std::lock_guard<std::mutex> lock(log_mutex);
        
        // Отримуємо поточний час
        std::time_t now = std::time(nullptr);
        char buf[20];
        std::strftime(buf, sizeof(buf), "%Y-%m-%d %H:%M:%S", std::localtime(&now));
        
        std::string entry = std::string("[") + buf + "] " + action;
        
        // Вивід у консоль
        std::cout << entry << std::endl;
        
        // Запис у файл (забезпечує збереження історії)
        std::ofstream logFile(LOG_FILE, std::ios::app); // ios::app додає запис у кінець файлу
        if (logFile.is_open()) {
            logFile << entry << "\n";
            logFile.close();
        }
    }

    // Метод для читання останніх записів логу (для відправки клієнту)
    static std::string getRecentLogs() {
        std::lock_guard<std::mutex> lock(log_mutex);
        std::ifstream logFile(LOG_FILE);
        std::string line, result;
        std::vector<std::string> lines;
        
        // Читаємо весь файл у пам'ять
        while (std::getline(logFile, line)) {
            lines.push_back(line);
        }
        
        // Повертаємо останні 20 рядків
        int start = (lines.size() > 20) ? lines.size() - 20 : 0;
        for (size_t i = start; i < lines.size(); ++i) {
            result += lines[i] + "\n";
        }
        return result.empty() ? "Log is empty." : result;
    }
};

// ==========================================
// 2. DOMAIN MODEL (Модель предметної області)
// Патерн: Поліморфізм та Спадкування
// ==========================================

// Абстрактний базовий клас угоди
class RealEstateDeal {
protected:
    int id;
    std::string propertyType; // Тип об'єкта (HOUSE/APT)
    std::string address;      // Адреса
    double area;              // Площа
    double basePrice;         // Базова ціна

public:
    RealEstateDeal(int _id, std::string pType, std::string addr, double ar, double price) 
        : id(_id), propertyType(pType), address(addr), area(ar), basePrice(price) {}

    virtual ~RealEstateDeal() = default;

    // Чисто віртуальні методи (Abstract methods)
    // Кожен нащадок (Продаж або Оренда) повинен реалізувати їх по-своєму.
    virtual double calculateCommission() const = 0; // Розрахунок комісії
    virtual std::string serialize() const = 0;      // Перетворення в рядок для файлу

    // Базовий метод для формування рядка з даними (Template Method)
    virtual std::string getDetails() const {
        std::stringstream ss;
        // Формат: ID|Type|Address|Area|Price
        ss << id << "|" << propertyType << "|" << address << "|" << area << "|" << std::fixed << std::setprecision(2) << basePrice;
        return ss.str();
    }

    int getId() const { return id; }
    double getPrice() const { return basePrice; }
    std::string getPropertyType() const { return propertyType; }
};

// Клас угоди купівлі-продажу
class SaleDeal : public RealEstateDeal {
public:
    SaleDeal(int _id, std::string pType, std::string addr, double ar, double price) 
        : RealEstateDeal(_id, pType, addr, ar, price) {}

    // Реалізація поліморфного методу: Комісія 3% від ціни продажу
    double calculateCommission() const override {
        return basePrice * 0.03; 
    }

    // Формат для файлу: SALE|ID|...
    std::string serialize() const override {
        std::stringstream ss;
        ss << "SALE|" << id << "|" << propertyType << "|" << address << "|" << area << "|" << basePrice;
        return ss.str();
    }

    // Додаємо "0" в кінці, бо у продажу немає терміну оренди
    std::string getDetails() const override {
        return "SALE|" + RealEstateDeal::getDetails() + "|0"; 
    }
};

// Клас угоди оренди
class RentDeal : public RealEstateDeal {
private:
    int durationMonths; // Додаткове поле: термін оренди

public:
    RentDeal(int _id, std::string pType, std::string addr, double ar, double price, int months) 
        : RealEstateDeal(_id, pType, addr, ar, price), durationMonths(months) {}

    // Реалізація поліморфного методу: Комісія 50% від місячної плати
    double calculateCommission() const override {
        return basePrice * 0.5; 
    }

    // Формат для файлу: RENT|ID|...|Duration
    std::string serialize() const override {
        std::stringstream ss;
        ss << "RENT|" << id << "|" << propertyType << "|" << address << "|" << area << "|" << basePrice << "|" << durationMonths;
        return ss.str();
    }

    // Додаємо реальний термін оренди в кінець рядка
    std::string getDetails() const override {
        std::stringstream ss;
        ss << "RENT|" << RealEstateDeal::getDetails() << "|" << durationMonths;
        return ss.str();
    }
};

// ==========================================
// 3. FACTORY & REPOSITORY PATTERNS
// ==========================================

// Фабрика для створення об'єктів (Factory Pattern)
class DealFactory {
public:
    // Статичний метод, що приймає вектор рядків і повертає готовий об'єкт потрібного типу
    static std::unique_ptr<RealEstateDeal> createFromData(const std::vector<std::string>& parts) {
        try {
            // Якщо перше слово "SALE" -> створюємо SaleDeal
            if (parts[0] == "SALE" && parts.size() >= 6) {
                return std::make_unique<SaleDeal>(
                    std::stoi(parts[1]), parts[2], parts[3], std::stod(parts[4]), std::stod(parts[5]));
            }
            // Якщо перше слово "RENT" -> створюємо RentDeal
            else if (parts[0] == "RENT" && parts.size() >= 7) {
                return std::make_unique<RentDeal>(
                    std::stoi(parts[1]), parts[2], parts[3], std::stod(parts[4]), std::stod(parts[5]), std::stoi(parts[6]));
            }
        } catch (...) {
            return nullptr; // Повертаємо null у випадку помилки парсингу
        }
        return nullptr;
    }
};

// Клас для роботи з файловою системою (Repository Pattern)
class FileRepository {
    std::string filename;
public:
    FileRepository(std::string fn) : filename(fn) {}

    // Збереження всього списку угод у файл
    void save(const std::vector<std::unique_ptr<RealEstateDeal>>& deals) {
        std::ofstream outFile(filename);
        if (!outFile) return;
        for (const auto& deal : deals) outFile << deal->serialize() << "\n";
        outFile.close();
    }

    // Завантаження рядків із файлу
    std::vector<std::string> load() {
        std::vector<std::string> lines;
        std::ifstream inFile(filename);
        if (!inFile) return lines;
        std::string line;
        while (std::getline(inFile, line)) {
            if (!line.empty()) lines.push_back(line);
        }
        inFile.close();
        return lines;
    }
};

// ==========================================
// 4. MANAGER (Контролер)
// Відповідає за бізнес-логіку
// ==========================================

class AgencyManager {
private:
    std::vector<std::unique_ptr<RealEstateDeal>> deals; // Поліморфний контейнер
    FileRepository repository;
    int nextId = 1; // Лічильник для генерації унікальних ID

    // Допоміжний метод для розбиття рядка за розділювачем '|'
    std::vector<std::string> split(const std::string &s, char delimiter) {
        std::vector<std::string> tokens;
        std::string token;
        std::istringstream tokenStream(s);
        while (std::getline(tokenStream, token, delimiter)) {
            tokens.push_back(token);
        }
        return tokens;
    }

public:
    AgencyManager() : repository(DB_FILE) {
        // Завантаження даних при старті (Persistence)
        auto lines = repository.load();
        int maxId = 0;
        for (const auto& line : lines) {
            auto parts = split(line, '|');
            auto deal = DealFactory::createFromData(parts);
            if (deal) {
                // Знаходимо максимальний ID, щоб продовжити нумерацію
                if (deal->getId() > maxId) maxId = deal->getId();
                deals.push_back(std::move(deal));
            }
        }
        nextId = maxId + 1;
        SystemLogger::log("System loaded. Total deals: " + std::to_string(deals.size()));
    }

    // Додавання нової угоди (Потокобезпечне)
    void addDeal(std::unique_ptr<RealEstateDeal> deal) {
        std::lock_guard<std::mutex> lock(db_mutex); // Блокуємо доступ іншим потокам
        deals.push_back(std::move(deal));
        nextId++;
        repository.save(deals); // Одразу зберігаємо у файл
        SystemLogger::log("New deal added. ID: " + std::to_string(nextId - 1));
    }

    // Видалення угоди за ID (Потокобезпечне)
    bool deleteDeal(int id) {
        std::lock_guard<std::mutex> lock(db_mutex);
        // Використовуємо lambda-вираз для пошуку
        auto it = std::remove_if(deals.begin(), deals.end(), 
            [id](const std::unique_ptr<RealEstateDeal>& deal) { return deal->getId() == id; });
        
        if (it != deals.end()) {
            deals.erase(it, deals.end());
            repository.save(deals); // Оновлюємо файл
            SystemLogger::log("Deal deleted. ID: " + std::to_string(id));
            return true;
        }
        return false;
    }

    int getNextId() const { return nextId; }

    // Отримання всіх угод у вигляді одного рядка для відправки клієнту
    std::string getAllDealsRaw() const {
        if (deals.empty()) return "EMPTY";
        std::stringstream ss;
        for (const auto& deal : deals) {
            // Додаємо розраховану комісію в кінець
            ss << deal->getDetails() << "|" << deal->calculateCommission() << ";";
        }
        return ss.str();
    }

    // Сортування угод (Потокобезпечне)
    void sortDeals(bool ascending) {
        std::lock_guard<std::mutex> lock(db_mutex);
        if (ascending) {
            std::sort(deals.begin(), deals.end(), 
                [](const std::unique_ptr<RealEstateDeal>& a, const std::unique_ptr<RealEstateDeal>& b) {
                    return a->getPrice() < b->getPrice(); // За зростанням ціни
                });
        } else {
            std::sort(deals.begin(), deals.end(), 
                [](const std::unique_ptr<RealEstateDeal>& a, const std::unique_ptr<RealEstateDeal>& b) {
                    return a->getPrice() > b->getPrice(); // За спаданням ціни
                });
        }
        SystemLogger::log("Data sorted " + std::string(ascending ? "ASC" : "DESC"));
    }

    // Формування статистики
    std::string getStatistics() const {
        double totalValue = 0;
        double totalCommission = 0;
        int houseCount = 0;
        int aptCount = 0;

        for (const auto& deal : deals) {
            totalValue += deal->getPrice();
            totalCommission += deal->calculateCommission(); // Поліморфний виклик
            if (deal->getPropertyType() == "HOUSE") houseCount++;
            else aptCount++;
        }

        std::stringstream ss;
        ss << "=== FINANCE ===\n"
           << "Total Market Value: $" << std::fixed << std::setprecision(2) << totalValue << "\n"
           << "Potential Revenue:  $" << totalCommission << "\n\n"
           << "=== INVENTORY ===\n"
           << "Total Units: " << deals.size() << "\n"
           << "Houses: " << houseCount << "\n"
           << "Apartments: " << aptCount;
        
        SystemLogger::log("Analytics requested.");
        return ss.str();
    }
};

// ==========================================
// 5. SERVER INFRASTRUCTURE (Інфраструктура сервера)
// ==========================================

// Функція обробки одного клієнта (виконується в окремому потоці)
void handle_client(SOCKET client_socket, AgencyManager& agency) {
    char buffer[BUFFER_SIZE] = {0};
    int valread = recv(client_socket, buffer, BUFFER_SIZE, 0); // Читаємо запит
    
    if (valread > 0) {
        std::string request(buffer);
        std::string response = "Error";
        
        // Розбір запиту за розділювачем '|'
        std::stringstream ss(request);
        std::string segment;
        std::vector<std::string> parts;
        while(std::getline(ss, segment, '|')) {
            parts.push_back(segment);
        }

        try {
            // Маршрутизація команд (Command Pattern)
            if (parts.empty()) response = "Empty Request";
            else if (parts[0] == "GET_ALL") {
                response = agency.getAllDealsRaw();
            }
            else if (parts[0] == "GET_STATS") {
                response = agency.getStatistics();
            }
            else if (parts[0] == "GET_LOGS") {
                response = SystemLogger::getRecentLogs();
            }
            else if (parts[0] == "SORT") {
                bool asc = (parts.size() >= 2 && parts[1] == "ASC");
                agency.sortDeals(asc);
                response = agency.getAllDealsRaw();
            }
            else if (parts[0] == "DELETE" && parts.size() >= 2) {
                if(agency.deleteDeal(std::stoi(parts[1]))) response = "Success";
                else response = "Error: Not Found";
            }
            // Додавання продажу: SALE|Type|Addr|Area|Price
            else if (parts[0] == "SALE" && parts.size() >= 5) {
                agency.addDeal(std::make_unique<SaleDeal>(
                    agency.getNextId(), parts[1], parts[2], std::stod(parts[3]), std::stod(parts[4])));
                response = "Success";
            }
            // Додавання оренди: RENT|Type|Addr|Area|Price|Duration
            else if (parts[0] == "RENT" && parts.size() >= 6) {
                agency.addDeal(std::make_unique<RentDeal>(
                    agency.getNextId(), parts[1], parts[2], std::stod(parts[3]), std::stod(parts[4]), std::stoi(parts[5])));
                response = "Success";
            }
        } catch (const std::exception& e) {
            response = "Server Exception: " + std::string(e.what());
            SystemLogger::log("Exception: " + std::string(e.what()));
        }

        // Відправка відповіді клієнту
        send(client_socket, response.c_str(), response.length(), 0);
    }
    closesocket(client_socket); // Закриваємо з'єднання
}

int main() {
    // Ініціалізація Winsock (тільки для Windows)
    #ifdef _WIN32
        WSADATA wsaData;
        WSAStartup(MAKEWORD(2, 2), &wsaData);
    #endif

    AgencyManager agency; // Створення головного менеджера
    SOCKET server_fd, new_socket;
    struct sockaddr_in address;
    socklen_t addrlen = sizeof(address);

    // Створення сокета
    if ((server_fd = socket(AF_INET, SOCK_STREAM, 0)) == INVALID_SOCKET) {
        std::cerr << "Socket failed" << std::endl;
        return 1;
    }

    // Налаштування адреси та порту
    address.sin_family = AF_INET;
    address.sin_addr.s_addr = INADDR_ANY; // Приймати з будь-якої IP-адреси
    address.sin_port = htons(PORT);

    // Прив'язка сокета до порту (Bind)
    if (bind(server_fd, (struct sockaddr*)&address, sizeof(address)) == SOCKET_ERROR) {
        std::cerr << "Bind failed" << std::endl;
        return 1;
    }

    // Прослуховування порту (Listen)
    if (listen(server_fd, 10) == SOCKET_ERROR) {
        std::cerr << "Listen failed" << std::endl;
        return 1;
    }

    SystemLogger::log("SERVER STARTED. Waiting for connections on port " + std::to_string(PORT));

    // Головний цикл сервера
    while (true) {
        // Очікування нового підключення (Accept)
        if ((new_socket = accept(server_fd, (struct sockaddr*)&address, &addrlen)) == INVALID_SOCKET) {
            continue;
        }
        
        // Багатопотоковість: Запуск обробки клієнта в окремому потоці
        // Це дозволяє серверу не блокуватися і приймати нові підключення.
        std::thread client_thread(handle_client, new_socket, std::ref(agency));
        client_thread.detach(); // Від'єднуємо потік (він працює незалежно)
    }

    #ifdef _WIN32
        WSACleanup();
    #endif
    return 0;
}