Put this card in the handheld's first card slot. Games can stay on a card in the second slot.

On a computer with Chrome or Edge, open "HippOS Setup.html" on this card's Tools drive: it sets the card up for your handheld. Or follow the steps below.

@AUTO_DETECTED@: nothing to do, just boot.

R36S and its clones (EE clones): before the first boot, copy the .dtb from the original card into the stock folder (see stock/README.txt). HippOS sets up the screen from it and picks R36S, EE clone or EE clone type 2 by itself, so the list below isn't needed for these.
This works for most handhelds in the list below too, in place of fdtfile.txt.

If yours is listed below, copy its file to the top of this partition and rename the copy to fdtfile.txt:
@DEVICE_FILES@

If the screen stays blank, ask in #rk3326 on the HippOS Discord (hippos-linux.org/discord) and say which handheld you have.
