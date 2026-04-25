#include <verilated.h>
#include <verilated_vcd_c.h>
#include "Vblink.h"
#include <iostream>

vluint64_t main_time = 0;

double sc_time_stamp() {
    return main_time;
}

int main(int argc, char** argv) {
    VerilatedContext* contextp = new VerilatedContext;
    contextp->commandArgs(argc, argv);
    contextp->traceEverOn(true);

    Vblink* top = new Vblink{contextp};

    VerilatedVcdC* tfp = new VerilatedVcdC;
    top->trace(tfp, 99);
    tfp->open("blink.vcd");

    top->clk = 0;
    top->reset = 1;

    // Reset for a few cycles
    for (int i = 0; i < 10; i++) {
        top->clk = !top->clk;
        top->eval();
        tfp->dump(main_time);
        main_time++;
    }

    top->reset = 0;

    // Run simulation long enough to see multiple LED toggles
    for (int i = 0; i < 100; i++) {
        top->clk = !top->clk;
        top->eval();
        tfp->dump(main_time);
        main_time++;
    }

    top->final();
    tfp->close();
    delete tfp;
    delete top;
    delete contextp;

    std::cout << "Simulation complete. Waveform written to blink.vcd" << std::endl;
    return 0;
}
