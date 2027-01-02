package dev.skyforge.ai.heart;

import com.mojang.blaze3d.platform.InputConstants;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.client.event.EntityRenderersEvent;
import net.neoforged.neoforge.client.event.RegisterKeyMappingsEvent;
import net.neoforged.neoforge.client.settings.KeyConflictContext;
import net.neoforged.neoforge.network.PacketDistributor;

/** The take-off key and the picture of a parked suit. */
public final class HeartClient {
   private static final KeyMapping OFF = new KeyMapping("key.skyforge.take_off", KeyConflictContext.IN_GAME, InputConstants.Type.KEYSYM, 82, "key.categories.skyforge");
   private static final KeyMapping PARTY = new KeyMapping("key.skyforge.house_party", KeyConflictContext.IN_GAME, InputConstants.Type.KEYSYM, 295, "key.categories.skyforge");
   private static final KeyMapping REMOTE = new KeyMapping("key.skyforge.remote", KeyConflictContext.IN_GAME, InputConstants.Type.KEYSYM, 92, "key.categories.skyforge");
   private static final KeyMapping SECOND = new KeyMapping("key.skyforge.second_fire", KeyConflictContext.IN_GAME, InputConstants.Type.KEYSYM, 342, "key.categories.skyforge");
   private static boolean second;
   /** Ticks of holding it takes, so that a brush of the key never opens the suit. */
   public static final int LONG = 11;
   private static boolean checked, spent;
   private static int held;

   private HeartClient() {
   }

   public static void start(IEventBus bus) {
      bus.addListener((RegisterKeyMappingsEvent e) -> {
         e.register(OFF);
         e.register(PARTY);
         e.register(REMOTE);
         e.register(SECOND);
      });
      bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> e.registerBlockEntityRenderer(dev.skyforge.ai.gear.Gear.STAND_ENTITY.get(), c -> new StandLook()));
      bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> e.registerBlockEntityRenderer(dev.skyforge.ai.care.Care.BAY_ENTITY.get(), c -> new dev.skyforge.ai.rig.BayLook()));
      bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> e.registerEntityRenderer(dev.skyforge.ai.gear.Gear.PARKED.get(), ParkedLook::new));
      bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> e.registerEntityRenderer(dev.skyforge.ai.gear.Gear.STAND_IN.get(), StandInLook::new));
      RemoteView.start(bus);
   }

   public static void tick(Minecraft mc) {
      if (!checked) {
         // R used to fire. Settings saved by an older version still say so: move firing to Y, once
         checked = true;
         for (KeyMapping k : mc.options.keyMappings) {
            // the third power was on \\ before the remote moved in
            if (k.getName().equals("key.skyforge.suit_power3") && k.same(REMOTE) && !k.isUnbound()) {
               k.setKey(InputConstants.Type.KEYSYM.getOrCreate(296));
               KeyMapping.resetMapping();
               mc.options.save();
            }
            if (k.getName().equals("key.skyforge.fire") && k.same(OFF) && !k.isUnbound()) {
               k.setKey(InputConstants.Type.KEYSYM.getOrCreate(89));
               KeyMapping.resetMapping();
               mc.options.save();
            }
         }
      }
      while (PARTY.consumeClick()) {
         if (mc.player != null && dev.skyforge.ai.forge.ForgeClient.ready()) {
            dev.skyforge.ai.forge.ForgeClient.ask(0, "party", mc.player.isShiftKeyDown() ? "off" : "key");
         }
      }
      while (REMOTE.consumeClick()) {
         if (mc.player != null && mc.screen == null && dev.skyforge.ai.forge.ForgeClient.ready()) {
            RemoteScreen.open();
         }
      }
      boolean pull = mc.player != null && mc.screen == null && SECOND.isDown() && SuitHelper.powered(mc.player);
      if (pull != second) {
         second = pull;
         if (mc.player != null && dev.skyforge.ai.forge.ForgeClient.ready()) {
            dev.skyforge.ai.forge.ForgeClient.ask(0, "second", pull ? "1" : "0");
         }
      }
      boolean tapped = false, able = mc.player != null && mc.player.getVehicle() == null && SuitHelper.active(mc.player) != null;
      while (OFF.consumeClick()) {
         tapped = true;
      }
      if (!OFF.isDown() || mc.screen != null) {
         if (able && !spent && (tapped || held > 0)) {
            mc.player.displayClientMessage(net.minecraft.network.chat.Component.literal("Hold " + OFF.getTranslatedKeyMessage().getString() + " to get out of the suit"), true);
         }
         held = 0;
         spent = false;
      } else if (able && !spent && ++held >= LONG) {
         spent = true;
         held = 0;
         PacketDistributor.sendToServer(new HeartKey(0));
      }
   }

   public static String remoteKey() {
      return REMOTE.getTranslatedKeyMessage().getString();
   }

   public static int held() {
      return held;
   }

   public static void call() {
      PacketDistributor.sendToServer(new HeartKey(1));
   }

   public static void remote(boolean on) {
      if (on) {
         RemoteScreen.open();
      } else {
         PacketDistributor.sendToServer(new HeartKey(0));
      }
   }
}
