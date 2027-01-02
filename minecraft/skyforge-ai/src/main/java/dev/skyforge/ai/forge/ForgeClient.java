package dev.skyforge.ai.forge;

import com.google.gson.JsonObject;
import com.mojang.blaze3d.platform.InputConstants;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.suit.SuitArmorItem;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BiConsumer;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ItemLike;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.EntityRenderersEvent;
import net.neoforged.neoforge.client.event.RegisterColorHandlersEvent;
import net.neoforged.neoforge.client.event.RegisterGuiLayersEvent;
import net.neoforged.neoforge.client.event.RegisterKeyMappingsEvent;
import net.neoforged.neoforge.client.settings.KeyConflictContext;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.network.PacketDistributor;

/** The forge on the player's own screen: keys, the power list, icon colours and answers coming back. */
public final class ForgeClient {
   private static final KeyMapping[] USE = {key("suit_power1", 91), key("suit_power2", 93), key("suit_power3", 296)};
   private static final KeyMapping OPEN = key("forge", 77), LOOK = key("display_settings", 39), SHAPE = key("suit_shape", 73), STYLE = key("flight_style", 61), NEXT = key("next_blaster", 96), INSPECT = key("look_blaster", 45);
   private static int holding;
   private static final Map<String, long[]> WAIT = new HashMap<>();
   /** Hears every answer the forge gives, with the number the question went out under. */
   public static BiConsumer<Integer, String> answers = (id, text) -> { };

   private ForgeClient() {
   }

   private static KeyMapping key(String name, int code) {
      return new KeyMapping("key.skyforge." + name, KeyConflictContext.IN_GAME, InputConstants.Type.KEYSYM, code, "key.categories.skyforge");
   }

   public static void start(IEventBus bus) {
      bus.addListener((RegisterKeyMappingsEvent e) -> {
         e.register(OPEN);
         e.register(LOOK);
         e.register(SHAPE);
         e.register(STYLE);
         e.register(NEXT);
         e.register(INSPECT);
         for (KeyMapping k : USE) {
            e.register(k);
         }
      });
      bus.addListener((RegisterGuiLayersEvent e) -> e.registerAboveAll(ResourceLocation.fromNamespaceAndPath("skyforge", "powers"), ForgeClient::draw));
      bus.addListener(ForgeClient::colours);
      bus.addListener((net.neoforged.fml.event.lifecycle.FMLClientSetupEvent e) -> e.enqueueWork(() -> Forge.CORE_ITEMS.forEach(i -> net.minecraft.client.renderer.item.ItemProperties.register(i.get(),
         ResourceLocation.fromNamespaceAndPath("skyforge", "shape"), (stack, level, who, seed) -> {
            CoreSpec c = Forge.core(stack);
            return c == null ? 0 : c.design.equals("orbits") && c.shape.equals("circle") ? 0.9F : CoreSpec.SHAPES.indexOf(c.shape) / 10F;
         }))));
      bus.addListener((net.neoforged.fml.event.lifecycle.FMLClientSetupEvent e) -> e.enqueueWork(() -> net.minecraft.client.renderer.item.ItemProperties.register(ModContent.NOVA_SEED.get(),
         ResourceLocation.fromNamespaceAndPath("skyforge", "shape"), (stack, level, who, seed) -> {
            CoreSpec c = Forge.heartOf(stack);
            return c != null && c.shape.equals("circle") ? 1 : 0;
         })));
      bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> e.registerBlockEntityRenderer(Forge.PRINTER_ENTITY.get(), c -> new PrinterRenderer()));
      PrinterBlock.open = () -> Minecraft.getInstance().setScreen(new BenchScreen());
      NeoForge.EVENT_BUS.addListener(net.neoforged.bus.api.EventPriority.HIGHEST, (ClientTickEvent.Post e) -> mine());
      NeoForge.EVENT_BUS.addListener((ClientTickEvent.Post e) -> tick());
      NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut e) -> {
         dev.skyforge.ai.gear.Body.toxin = 0;
         dev.skyforge.ai.motion.Edges.clear();
         WAIT.clear();
         if (net.neoforged.neoforge.server.ServerLifecycleHooks.getCurrentServer() == null) {
            Forge.clear();
         }
      });
      Forge.client = ForgeClient::heard;
   }

   private static void heard(JsonObject o) {
      Minecraft mc = Minecraft.getInstance();
      switch (o.get("t").getAsString()) {
         case "used" -> {
            WAIT.put(o.get("name").getAsString(), new long[]{now(), o.get("ticks").getAsLong()});
            dev.skyforge.ai.Copilot.used(o.get("name").getAsString());
         }
         case "answer" -> {
            int id = o.get("id").getAsInt();
            String text = o.get("text").getAsString();
            if (id > 0) {
               answers.accept(id, text);
            } else if (mc.screen instanceof ForgeScreen s) {
               s.told(text);
            } else if (mc.screen instanceof dev.skyforge.ai.heart.RemoteScreen s && !text.isEmpty()) {
               s.say(text);
            } else if (id == 0 && mc.player != null && !text.isEmpty()) {
               mc.player.displayClientMessage(Component.literal(text), true);
            }
         }
         case "edge" -> dev.skyforge.ai.motion.Edges.keep(o.get("id").getAsInt(), o.get("ticks").getAsInt());
         case "parry" -> dev.skyforge.ai.motion.Motion.parried(o.get("id").getAsInt());
         case "limb" -> dev.skyforge.ai.motion.Strider.strike(o);
         case "plate" -> dev.skyforge.ai.motion.Liquid.plated(o);
         case "goliath" -> dev.skyforge.ai.motion.GoliathLook.told(o);
         case "cough" -> dev.skyforge.ai.motion.Hurt.cough(o);
         case "toxin" -> dev.skyforge.ai.gear.Body.toxin = o.get("v").getAsInt();
         case "cores" -> {
            if (mc.screen == null) {
               mc.setScreen(new CoreScreen(o));
            }
         }
         case "remotes" -> dev.skyforge.ai.heart.RemoteScreen.told(o);
         case "site" -> dev.skyforge.ai.NanoPilot.site(o);
         case "printed" -> dev.skyforge.ai.Link.tell("arrived", o.get("name").getAsString() + " is printed. Now they pick its core and its two fires on the screen at the machine, or tell you which; then they step into it to put it on.");
         case "all" -> {
            if (mc.screen instanceof ForgeScreen s) {
               s.refresh();
            }
         }
         default -> {
         }
      }
   }

   private static long now() {
      return Minecraft.getInstance().level == null ? 0 : Minecraft.getInstance().level.getGameTime();
   }

   public static boolean ready() {
      var c = Minecraft.getInstance().getConnection();
      return c != null && c.hasChannel(Note.TYPE);
   }

   public static void ask(int id, String op, String name) {
      JsonObject o = new JsonObject();
      o.addProperty("op", op);
      o.addProperty("name", name);
      ask(id, o);
   }

   public static void ask(int id, JsonObject o) {
      o.addProperty("id", id);
      PacketDistributor.sendToServer(Note.of(o));
   }

   public static void open() {
      Minecraft.getInstance().setScreen(new ForgeScreen());
   }

   private static void tick() {
      Minecraft mc = Minecraft.getInstance();
      if (mc.player == null) {
         return;
      }
      while (SHAPE.consumeClick()) {
         ask(0, "shape", "");
      }
      while (STYLE.consumeClick()) {
         dev.skyforge.ai.view.FlightScreen.open();
      }
      boolean tapped = false, powered = ready() && SuitHelper.powered(mc.player), able = powered && SuitHelper.active(mc.player).nano();
      while (NEXT.consumeClick()) {
         tapped = true;
      }
      if (tapped && powered && !able) {
         mc.player.displayClientMessage(net.minecraft.network.chat.Component.literal("Only a nano suit can grow other weapons"), true);
      }
      if (NEXT.isDown() && mc.screen == null) {                          // held: it turns into its other form, or back
         if (holding >= 0 && ++holding >= 8) {
            holding = -1;
            if (able) {
               var out = dev.skyforge.ai.arms.Guns.of(mc.player);
               ask(-1, "style", "turn:-1");
               mc.player.displayClientMessage(net.minecraft.network.chat.Component.literal((out.form() ? dev.skyforge.ai.arms.Guns.base(mc.player) : dev.skyforge.ai.arms.Guns.into(mc.player)).label), true);
            }
         }
      } else {
         if (able && holding >= 0 && (tapped || holding > 0)) {
            var next = dev.skyforge.ai.arms.Gun.values()[(dev.skyforge.ai.arms.Guns.base(mc.player).ordinal() + 1) % dev.skyforge.ai.arms.Gun.OWN];
            ask(-1, "style", "gun:" + next.ordinal());
            mc.player.displayClientMessage(net.minecraft.network.chat.Component.literal(next.label), true);
         }
         holding = 0;
      }
      while (INSPECT.consumeClick()) {
         if (able) {
            ask(-1, "style", "look:0");
         }
      }
      while (LOOK.consumeClick()) {
         mc.setScreen(new dev.skyforge.ai.view.LookScreen());
      }
      while (OPEN.consumeClick()) {
         open();
      }
      for (int i = 0; i < USE.length; i++) {
         while (USE[i].consumeClick()) {
            if (i < Forge.keyed(mc.player).size() && ready()) {
               ask(-1, "power", String.valueOf(i + 1));
            }
         }
      }
   }

   /** The powers that work on a key, with how long until each is ready. */
   private static void draw(GuiGraphics g, DeltaTracker delta) {
      Minecraft mc = Minecraft.getInstance();
      LocalPlayer p = mc.player;
      if (p == null || mc.options.hideGui || mc.screen != null) {
         return;
      }
      List<Power> all = Forge.keyed(p);
      if (all.isEmpty()) {
         return;
      }
      boolean visor = SuitHelper.worn(p, net.minecraft.world.entity.EquipmentSlot.HEAD) != null;          // the helmet's own display fills the left side
      int colour = colour(p), shown = Math.min(USE.length, all.size()), y = visor ? Math.round(g.guiHeight() * 0.44F) : g.guiHeight() - 14 - 13 * shown;
      for (int i = 0; i < shown; i++) {
         Power power = all.get(i);
         long[] w = WAIT.get(power.name());
         float left = w == null || w[1] == 0 ? 0 : Math.clamp((w[0] + w[1] - now()) / (float)w[1], 0, 1);
         String key = USE[i].getTranslatedKeyMessage().getString().toUpperCase().replace("KEYPAD ", "N");
         int wide = Math.min(mc.font.width(power.name()) + 24, g.guiWidth() / 2 - 104), x = visor ? g.guiWidth() - 12 - wide : 6;
         g.fill(x, y, x + wide, y + 12, 0x90080C14);
         g.fill(x, y + 11, x + Math.round(wide * (1 - left)), y + 12, 0xFF000000 | colour);
         g.fill(x, y, x + 15, y + 11, left > 0 ? 0xFF2A313C : 0xFF000000 | Skins.mix(colour, 0, 0.45F));
         g.drawCenteredString(mc.font, key.length() > 2 ? key.substring(0, 2) : key, x + 8, y + 2, 0xFFFFFFFF);
         g.drawString(mc.font, mc.font.plainSubstrByWidth(power.name(), wide - 20), x + 19, y + 2, left > 0 ? 0xFF7C8796 : 0xFFE8F2FA);
         y += 13;
      }
   }

   private static int colour(LocalPlayer p) {
      Blueprint b = Forge.of(dev.skyforge.suit.SuitHelper.active(p));
      CoreSpec c = Forge.coreIn(p);
      return b != null ? b.glow : c != null ? c.colour : 0x7FE8FF;
   }

   private static void colours(RegisterColorHandlersEvent.Item e) {
      List<ItemLike> pieces = new ArrayList<>();
      for (Suit s : Suit.values()) {
         if (Forge.slot(s) >= 0) {
            ModContent.ARMOR.get(s).values().forEach(i -> pieces.add(i.get()));
         }
      }
      e.register((ItemStack stack, int layer) -> {
         Blueprint b = stack.getItem() instanceof SuitArmorItem a ? Forge.of(a.suit) : null;
         if (b == null) {
            return layer == 2 ? 0xFF20242A : 0xFF7A828C;
         }
         return 0xFF000000 | switch (layer) {
            case 0 -> b.primary;
            case 1 -> b.secondary;
            case 2 -> b.dark;
            default -> b.glow;
         };
      }, pieces.toArray(ItemLike[]::new));
      e.register((ItemStack stack, int layer) -> {
         CoreSpec c = Forge.core(stack);
         return layer == 0 ? -1 : 0xFF000000 | (c == null ? 0x6A7078 : c.colour);
      }, Forge.CORE_ITEMS.toArray(ItemLike[]::new));
      e.register((ItemStack stack, int layer) -> {              // the light of a reactor takes the colour of the core it was grown round
         CoreSpec c = layer == 0 ? null : Forge.heartOf(stack);
         return layer == 0 ? -1 : c == null ? 0x00FFFFFF : 0xFF000000 | c.colour;
      }, ModContent.NOVA_SEED.get());
   }

   /** The heart slot's own screen opens with G, and so do the missiles. In a suit that key is the suit's. */
   private static void mine() {
      Minecraft mc = Minecraft.getInstance();
      if (mc.player == null || mc.screen != null || !SuitHelper.powered(mc.player)) {
         return;
      }
      net.minecraft.client.KeyMapping theirs = null, ours = null;
      for (var k : mc.options.keyMappings) {
         if (k.getName().equals("key.curios.open.desc")) {
            theirs = k;
         } else if (k.getName().equals("key.skyforge.missile")) {
            ours = k;
         }
      }
      if (theirs != null && ours != null && theirs.getKey().equals(ours.getKey())) {
         while (theirs.consumeClick()) {
         }
      }
   }
}
