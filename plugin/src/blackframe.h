// Wardrobe Studio: holds the black in every frame that is handed to the overlay. All rights reserved.
#pragma once
struct BlackFrame {
    bool drawn = false;
    template <class Draw, class Wait>
    void handOver(Draw draw, Wait wait) {
        if (!drawn) draw();
        drawn = false;
        wait();
    }
};
