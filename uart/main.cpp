#include <verilated.h>
#include <verilated_vcd_c.h>
#include "Vuart.h"
#include <iostream>

vluint64_t main_time = 0;

double sc_time_stamp() {
    return main_time;
}

// Advance one full clock cycle (posedge + negedge)
void tick(Vuart* top, VerilatedVcdC* tfp) {
    top->clk = !top->clk; top->eval(); tfp->dump(main_time); main_time++;
    top->clk = !top->clk; top->eval(); tfp->dump(main_time); main_time++;
}

// Helper: send one UART byte on rx line
// Returns true if rx_done pulsed during reception
bool send_byte(Vuart* top, VerilatedVcdC* tfp, uint8_t byte, int ticks_per_bit) {
    bool saw_done = false;

    // Start bit
    top->rx = 0;
    for (int i = 0; i < ticks_per_bit; i++) {
        tick(top, tfp);
        if (top->rx_done) saw_done = true;
    }

    // Data bits (LSB first)
    for (int bit = 0; bit < 8; bit++) {
        top->rx = (byte >> bit) & 1;
        for (int i = 0; i < ticks_per_bit; i++) {
            tick(top, tfp);
            if (top->rx_done) saw_done = true;
        }
    }

    // Stop bit
    top->rx = 1;
    for (int i = 0; i < ticks_per_bit; i++) {
        tick(top, tfp);
        if (top->rx_done) saw_done = true;
    }

    return saw_done;
}

int main(int argc, char** argv) {
    VerilatedContext* contextp = new VerilatedContext;
    contextp->commandArgs(argc, argv);
    contextp->traceEverOn(true);

    Vuart* top = new Vuart{contextp};

    VerilatedVcdC* tfp = new VerilatedVcdC;
    top->trace(tfp, 99);
    tfp->open("uart.vcd");

    top->clk = 0;
    top->reset = 1;
    top->rx = 1; // idle state

    // Reset for a few cycles
    for (int i = 0; i < 10; i++) tick(top, tfp);

    top->reset = 0;

    // Run a few idle cycles
    for (int i = 0; i < 20; i++) tick(top, tfp);

    // Send byte 0x55 (01010101)
    std::cout << "Sending byte 0x55..." << std::endl;
    bool saw_done = send_byte(top, tfp, 0x55, 10);

    std::cout << "rx_data = 0x" << std::hex << (int)top->rx_data << std::dec << std::endl;
    std::cout << "rx_done = " << (saw_done ? "pulsed" : "never set") << std::endl;

    if (top->rx_data == 0x55 && saw_done) {
        std::cout << "PASS: Received correct byte!" << std::endl;
    } else {
        std::cout << "FAIL: Byte mismatch or rx_done not set" << std::endl;
    }

    // Send another byte 0xA3
    std::cout << "Sending byte 0xA3..." << std::endl;
    saw_done = send_byte(top, tfp, 0xA3, 10);

    std::cout << "rx_data = 0x" << std::hex << (int)top->rx_data << std::dec << std::endl;
    std::cout << "rx_done = " << (saw_done ? "pulsed" : "never set") << std::endl;

    if (top->rx_data == 0xA3 && saw_done) {
        std::cout << "PASS: Received correct byte!" << std::endl;
    } else {
        std::cout << "FAIL: Byte mismatch or rx_done not set" << std::endl;
    }

    top->final();
    tfp->close();
    delete tfp;
    delete top;
    delete contextp;

    std::cout << "Simulation complete. Waveform written to uart.vcd" << std::endl;
    return 0;
}
