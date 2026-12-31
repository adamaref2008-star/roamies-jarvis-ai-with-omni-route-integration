package dev.skyforge.ai.motion;

import com.mojang.brigadier.arguments.StringArgumentType;
import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.commands.Commands;
import net.minecraft.commands.SharedSuggestionProvider;
import net.minecraft.network.chat.Component;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RegisterClientCommandsEvent;
import net.neoforged.neoforge.common.NeoForge;

/** /skyforge_moves: holds any move of the animation pack on your own body, on the ground or in the air. "tour" goes through all of them. Only you see it. */
final class Moves {
   static final List<String> ALL = List.of("hover", "forward", "backward", "reverse", "lunge", "up", "down", "strafe_left", "strafe_right", "turn_left", "turn_right", "boost", "bank_left", "bank_right",
      "ignite", "brake", "stop", "takeoff", "land", "land_soft", "fall", "idle_hand", "idle_recline", "idle_tip");
   private static final int EACH = 50;
   private static int tour = -1;

   private Moves() {
   }

   static void start() {
      NeoForge.EVENT_BUS.addListener((RegisterClientCommandsEvent e) -> e.getDispatcher().register(Commands.literal("skyforge_moves")
         .then(Commands.argument("move", StringArgumentType.word()).suggests((c, b) -> {
            b.suggest("tour").suggest("off");
            return SharedSuggestionProvider.suggest(ALL, b);
         }).executes(c -> pick(StringArgumentType.getString(c, "move"))))));
      NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut e) -> {
         tour = -1;
         Flight.trial = null;
      });
      NeoForge.EVENT_BUS.addListener((ClientTickEvent.Post e) -> {
         if (tour >= 0 && Minecraft.getInstance().player != null) {
            if (tour / EACH >= ALL.size()) {
               pick("off");
            } else {
               show(ALL.get(tour++ / EACH));
            }
         }
      });
   }

   private static int pick(String name) {
      Minecraft mc = Minecraft.getInstance();
      tour = name.equals("tour") ? 0 : -1;
      if (name.equals("off")) {
         Flight.trial = null;
         mc.options.setCameraType(CameraType.FIRST_PERSON);
         return 1;
      }
      if (tour < 0 && !ALL.contains(name)) {
         mc.player.displayClientMessage(Component.literal("No move called " + name + ". Try tour, off, or one of: " + String.join(", ", ALL)).withStyle(ChatFormatting.RED), false);
         return 0;
      }
      if (mc.options.getCameraType().isFirstPerson()) {
         mc.options.setCameraType(CameraType.THIRD_PERSON_BACK);
      }
      show(tour == 0 ? ALL.get(0) : name);
      return 1;
   }

   private static void show(String name) {
      if (!name.equals(Flight.trial)) {
         Flight.trial = name;
         Minecraft.getInstance().player.displayClientMessage(Component.literal(name.replace('_', ' ') + "   (/skyforge_moves off to stop)"), true);
      }
   }
}
