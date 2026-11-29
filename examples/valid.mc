// A program that uses every feature of the language
int age = 20;
float gpa = 3.5;
char grade = 'A';
string name = "Sara";
bool passed = true;

float bonus = gpa * 2 + 1;       // int -> float coercion
int count = 3;

while (count > 0) {
    if (count == 2) {
        print("two left");
    } else {
        print(count);
    }
    count = count - 1;
}

if (age > 18 && passed) {
    print(name);
    print(grade);
    print(bonus);
}
print(5 + 3 * 2);                // folded at compile time
print(7 / 2);                    // integer division
print(!passed || gpa >= 2.0);
