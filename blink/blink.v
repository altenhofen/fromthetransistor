module blink #(
    parameter [31:0] THRESHOLD = 50_000_000
) (
    input wire clk,
    input wire reset,
    output reg led
);

    reg [31:0] counter;

    always @(posedge clk) begin
        if (reset) begin
            counter <= 0;
            led <= 0;
        end else begin
            counter <= counter + 1;
            if (counter == THRESHOLD) begin
                led <= ~led;
                counter <= 0;
            end
        end
    end

endmodule
