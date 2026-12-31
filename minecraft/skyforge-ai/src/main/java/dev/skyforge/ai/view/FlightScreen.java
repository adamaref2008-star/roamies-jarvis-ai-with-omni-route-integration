package dev.skyforge.ai.view;

import com.mojang.math.Axis;
import dev.skyforge.ai.forge.ForgeClient;
import dev.skyforge.ai.gear.FlightStyle;
import dev.skyforge.ai.gear.FlightStyle.Fly;
import dev.skyforge.ai.gear.FlightStyle.Land;
import dev.skyforge.ai.motion.Flight;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** Picks how you fly and how you land, with your own suit showing each one as you go down the list. */
public final class FlightScreen extends Screen {
   private static final int WIDE = 356, TALL = 196, SIDE = 96, ROW = 18;
   /** What the suit goes through to show off a way of flying, and for how many ticks each. */
   private static final String[] SHOW = {"hover", "glide", "cruise", "bank_right", "cruise", "flare"};
   private static final int[] LONG = {34, 30, 46, 34, 24, 28};
   private int x, y, fly, land, at;
   private boolean landing;

   private FlightScreen() {
      super(Component.literal("Flight style"));
   }

   public static void open() {
      Minecraft mc = Minecraft.getInstance();
      if (mc.player == null) {
         return;
      }
      if (SuitHelper.active(mc.player) == null) {
         mc.player.displayClientMessage(Component.literal("Put a suit on first, then pick how it flies."), true);
         return;
      }
      mc.setScreen(new FlightScreen());
   }

   @Override
   protected void init() {
      x = (width - WIDE) / 2;
      y = (height - TALL) / 2;
      fly = FlightStyle.fly(minecraft.player).ordinal();
      land = FlightStyle.land(minecraft.player).ordinal();
      for (Fly f : Fly.values()) {
         addRenderableWidget(Sleek.of(f.label, x + 8, y + 32 + f.ordinal() * ROW, SIDE, 16, b -> {
            fly = f.ordinal();
            show(false);
            send("fly:" + fly);
         }).left().on(() -> fly == f.ordinal()));
      }
      for (Land l : Land.values()) {
         addRenderableWidget(Sleek.of(l.label, x + WIDE - 8 - SIDE, y + 32 + l.ordinal() * ROW, SIDE, 16, b -> {
            land = l.ordinal();
            show(true);
            send("land:" + land);
         }).left().on(() -> land == l.ordinal()));
      }
      addRenderableWidget(Sleek.of("Done", x + WIDE - 8 - SIDE, y + TALL - 23, SIDE, 16, b -> onClose()).strong());
      show(landing);
   }

   private void show(boolean landing) {
      this.landing = landing;
      at = 0;
   }

   private static void send(String what) {
      if (ForgeClient.ready()) {
         ForgeClient.ask(-1, "style", what);
      }
   }

   @Override
   public void tick() {
      LocalPlayer p = minecraft.player;
      if (p == null || SuitHelper.active(p) == null || !p.isAlive()) {
         onClose();
         return;
      }
      if (landing) {
         Land l = Land.values()[land] == Land.AUTO ? at / 70 % 2 == 0 ? Land.STEP : Land.POINT : Land.values()[land];
         int k = at % 70 - 18;
         if (k < 0) {
            Flight.show("approach", at % 70, fly);
         } else if (k < l.ticks) {
            Flight.show(l.clip, k, fly);
         } else {
            Flight.show("stand", 0, fly);
         }
      } else {
         int all = 0, k;
         for (int n : LONG) {
            all += n;
         }
         k = at % all;
         for (int i = 0; i < SHOW.length; i++) {
            if (k < LONG[i]) {
               Flight.show(SHOW[i], SHOW[i].equals("flare") ? k : at, fly);
               break;
            }
            k -= LONG[i];
         }
      }
      at++;
   }

   @Override
   public void removed() {
      Flight.show(null, 0, 0);
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      LocalPlayer p = minecraft.player;
      int tint = Sleek.tint = 0xFF000000 | dev.skyforge.client.SuitRender.glowColor(SuitHelper.active(p) == null ? dev.skyforge.suit.Suit.VANGUARD : SuitHelper.active(p));
      Sleek.panel(g, x, y, WIDE, TALL, tint);
      g.drawString(font, "FLIGHT STYLE", x + 8, y + 6, tint, false);
      g.drawString(font, "How you fly", x + 9, y + 21, 0xFFB8D8E6, false);
      g.drawString(font, "How you land", x + WIDE - 7 - SIDE, y + 21, 0xFFB8D8E6, false);
      int l = x + SIDE + 14, r = x + WIDE - SIDE - 14, t = y + 20, b = y + TALL - 28;
      g.fillGradient(l, t, r, b, 0x08FFFFFF, Ink.fade(tint, 0.16F));
      g.fill(l, b - 1, r, b, Ink.fade(tint, 0.6F));
      g.drawString(font, landing ? Land.values()[land].about : Fly.values()[fly].about, x + 9, y + TALL - 18, 0xFFC4D3DF, false);
      g.enableScissor(l, t, r, b);
      body(g, p, (l + r) / 2, (t + b) / 2);
      g.disableScissor();
   }

   /** Your own body from the side, turned a little back and forth so every angle comes by. */
   private static void body(GuiGraphics g, LocalPlayer p, int cx, int cy) {
      float body = p.yBodyRot, bodyOld = p.yBodyRotO, yaw = p.getYRot(), yawOld = p.yRotO, pitch = p.getXRot(), pitchOld = p.xRotO, head = p.yHeadRot, headOld = p.yHeadRotO;
      p.yBodyRot = p.yBodyRotO = p.yHeadRot = p.yHeadRotO = 180;
      p.setYRot(180);
      p.setXRot(0);
      p.yRotO = 180;
      p.xRotO = 0;
      float turn = 62 + 34 * Mth.sin((System.currentTimeMillis() % 9000) / 9000F * Mth.TWO_PI);
      Quaternionf stand = Axis.ZP.rotationDegrees(180).mul(Axis.XP.rotationDegrees(-8)).mul(Axis.YP.rotationDegrees(turn));
      try {
         InventoryScreen.renderEntityInInventory(g, cx, cy, 57, new Vector3f(0, p.getBbHeight() / 2, 0), stand, null, p);
      } finally {
         p.yBodyRot = body;
         p.yBodyRotO = bodyOld;
         p.setYRot(yaw);
         p.yRotO = yawOld;
         p.setXRot(pitch);
         p.xRotO = pitchOld;
         p.yHeadRot = head;
         p.yHeadRotO = headOld;
      }
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }
}
