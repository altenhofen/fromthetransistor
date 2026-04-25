// uart in verilog

module uart(
    input wire rx 
    input wire clk,
    reg started,
    reg ticks,
    reg [3:0] qty_recv,
    // 1 byte
    reg [7:0] recv_bits
    integer baudrate = 
);

always @(negedge rx) begin
    started <= 1;
end

always @(posedge clk) begin
    if (started) begin
        ticks <= ticks + 1;
        if (ticks == 434) begin
            ticks <= 0;
            recv_bits <= {rx, recv_bits[7:1]};
            qty_recv <= qty_recv + 1;
        end

// if received all 8 bits, started = 0
    if (qty_recv == 8) begin
        started <= 0;
        qty_recv <= 0;
    end
end

endmodule
